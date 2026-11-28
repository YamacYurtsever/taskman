"""File-backed OAuth 2.1 store for the MCP connector.

Holds dynamically registered clients, short-lived authorization codes, and
access/refresh token pairs bound to a user's email. Secrets (codes, access
tokens, refresh tokens) are only ever stored as SHA-256 hashes.
"""
import base64
import fcntl
import hashlib
import json
import os
import secrets
import time
from contextlib import contextmanager
from urllib.parse import urlparse

from server import constants
from server.services.utils import ServiceError, utc_now

STORE_PATH = constants.MCP_OAUTH_PATH

SCOPES = ("read", "write", "delete")
ACCESS_TTL = 60 * 60
REFRESH_TTL = 60 * 60 * 24 * 30
CODE_TTL = 60 * 10
MAX_CLIENTS = 200

_FORBIDDEN_SCHEMES = {"javascript", "data", "file", "vbscript", "about"}
_LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "[::1]", "::1"}


# ─────────────────────────── Storage ───────────────────────────

def _empty() -> dict:
    return {"clients": {}, "codes": {}, "tokens": []}


@contextmanager
def _locked():
    """Load the store under an exclusive lock and save it back on exit."""
    STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    lock_path = STORE_PATH.with_name(STORE_PATH.name + ".lock")
    with open(lock_path, "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            data = json.loads(STORE_PATH.read_text())
        except (FileNotFoundError, json.JSONDecodeError):
            data = _empty()
        try:
            yield data
        finally:
            # Saved even when the caller raises: a rejected redemption must
            # still consume the code / drop expired entries.
            tmp = STORE_PATH.with_name(STORE_PATH.name + ".tmp")
            tmp.write_text(json.dumps(data, indent=2))
            os.chmod(tmp, 0o600)
            os.replace(tmp, STORE_PATH)


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _prune(data: dict) -> None:
    now = time.time()
    data["codes"] = {h: c for h, c in data["codes"].items() if c["expires"] > now}
    data["tokens"] = [t for t in data["tokens"] if t["refreshExpires"] > now]


# ─────────────────────────── Scopes ───────────────────────────

def parse_scopes(raw: str | list | None) -> list[str]:
    """Normalise a requested scope string. `read` is always included and
    `delete` implies `write`; unknown scopes are rejected."""
    if isinstance(raw, str):
        raw = raw.split()
    requested = set(raw or ["read"])
    unknown = requested - set(SCOPES)
    if unknown:
        raise ServiceError(f"unknown scope '{sorted(unknown)[0]}'")
    requested.add("read")
    if "delete" in requested:
        requested.add("write")
    return [s for s in SCOPES if s in requested]


# ─────────────────────────── Clients ───────────────────────────

def valid_redirect_uri(uri: str) -> bool:
    try:
        parsed = urlparse(uri)
    except ValueError:
        return False
    if not parsed.scheme or parsed.scheme in _FORBIDDEN_SCHEMES or parsed.fragment:
        return False
    if parsed.scheme == "https":
        return bool(parsed.netloc)
    if parsed.scheme == "http":
        return parsed.hostname in _LOOPBACK_HOSTS or parsed.netloc in _LOOPBACK_HOSTS
    return True  # custom scheme for native/desktop clients


def register_client(metadata: dict) -> dict:
    redirect_uris = metadata.get("redirect_uris")
    if not isinstance(redirect_uris, list) or not redirect_uris:
        raise ServiceError("redirect_uris is required")
    if not all(isinstance(u, str) and valid_redirect_uri(u) for u in redirect_uris):
        raise ServiceError("invalid redirect_uri")

    client = {
        "client_id": secrets.token_urlsafe(16),
        "client_name": str(metadata.get("client_name") or "MCP client")[:100],
        "redirect_uris": redirect_uris,
        "createdAt": utc_now(),
    }
    with _locked() as data:
        if len(data["clients"]) >= MAX_CLIENTS:
            oldest = sorted(data["clients"].values(), key=lambda c: c["createdAt"])[0]
            del data["clients"][oldest["client_id"]]
        data["clients"][client["client_id"]] = client
    return client


def get_client(client_id: str | None) -> dict | None:
    if not client_id:
        return None
    with _locked() as data:
        return data["clients"].get(client_id)


# ─────────────────────────── Codes & Tokens ───────────────────────────

def create_code(client_id: str, email: str, redirect_uri: str, code_challenge: str, scopes: list[str]) -> str:
    code = secrets.token_urlsafe(32)
    with _locked() as data:
        _prune(data)
        data["codes"][_hash(code)] = {
            "clientId": client_id,
            "email": email,
            "redirectUri": redirect_uri,
            "codeChallenge": code_challenge,
            "scopes": scopes,
            "expires": time.time() + CODE_TTL,
        }
    return code


def pkce_matches(verifier: str, challenge: str) -> bool:
    digest = hashlib.sha256(verifier.encode()).digest()
    expected = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
    return secrets.compare_digest(expected, challenge)


def _issue(data: dict, client: dict, email: str, scopes: list[str], token_id: str | None = None) -> dict:
    access, refresh = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    now = time.time()
    record = {
        "id": token_id or secrets.token_hex(8),
        "email": email,
        "clientId": client["client_id"],
        "clientName": client["client_name"],
        "scopes": scopes,
        "createdAt": utc_now(),
        "accessHash": _hash(access),
        "accessExpires": now + ACCESS_TTL,
        "refreshHash": _hash(refresh),
        "refreshExpires": now + REFRESH_TTL,
    }
    data["tokens"].append(record)
    return {
        "access_token": access,
        "token_type": "Bearer",
        "expires_in": ACCESS_TTL,
        "refresh_token": refresh,
        "scope": " ".join(scopes),
    }


def exchange_code(code: str, client_id: str, redirect_uri: str, code_verifier: str) -> dict:
    """Redeem an authorization code (single use). Raises ServiceError('invalid_grant')."""
    with _locked() as data:
        _prune(data)
        record = data["codes"].pop(_hash(code or ""), None)
        client = data["clients"].get(client_id or "")
        if (
            not record
            or not client
            or record["clientId"] != client_id
            or record["redirectUri"] != redirect_uri
            or not code_verifier
            or not pkce_matches(code_verifier, record["codeChallenge"])
        ):
            raise ServiceError("invalid_grant")
        return _issue(data, client, record["email"], record["scopes"])


def refresh(refresh_token: str, client_id: str) -> dict:
    """Rotate a refresh token. The old pair is invalidated."""
    with _locked() as data:
        _prune(data)
        h = _hash(refresh_token or "")
        record = next((t for t in data["tokens"] if t["refreshHash"] == h), None)
        client = data["clients"].get(client_id or "")
        if not record or not client or record["clientId"] != client_id:
            raise ServiceError("invalid_grant")
        data["tokens"].remove(record)
        return _issue(data, client, record["email"], record["scopes"], token_id=record["id"])


def authenticate(access_token: str) -> dict | None:
    """Resolve a bearer token to {email, scopes}, or None if unknown/expired."""
    if not access_token:
        return None
    h = _hash(access_token)
    with _locked() as data:
        for t in data["tokens"]:
            if secrets.compare_digest(t["accessHash"], h) and t["accessExpires"] > time.time():
                return {"email": t["email"], "scopes": t["scopes"], "tokenId": t["id"]}
    return None


def revoke_token(raw_token: str) -> None:
    """RFC 7009 revocation by access or refresh token value. Unknown tokens are a no-op."""
    h = _hash(raw_token or "")
    with _locked() as data:
        data["tokens"] = [t for t in data["tokens"] if h not in (t["accessHash"], t["refreshHash"])]


def list_connections(email: str) -> list[dict]:
    with _locked() as data:
        _prune(data)
        return [
            {
                "id": t["id"],
                "clientName": t["clientName"],
                "scopes": t["scopes"],
                "createdAt": t["createdAt"],
            }
            for t in data["tokens"]
            if t["email"] == email
        ]


def revoke_connection(email: str, token_id: str) -> bool:
    with _locked() as data:
        before = len(data["tokens"])
        data["tokens"] = [t for t in data["tokens"] if not (t["id"] == token_id and t["email"] == email)]
        return len(data["tokens"]) != before

