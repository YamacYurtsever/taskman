"""MCP connector routes: the `/mcp` endpoint, its OAuth 2.1 authorization
server (discovery, dynamic client registration, authorize/consent, token,
revoke), and the session-authenticated connection management API."""
import os
import secrets
from html import escape
from urllib.parse import urlencode

from flask import Blueprint, Response, jsonify, redirect, request, session

from server.services import auth, mcp_oauth, mcp_tools
from server.services.utils import ServiceError

bp = Blueprint("mcp", __name__)

_CORS_PREFIXES = ("/mcp", "/.well-known/", "/oauth/token", "/oauth/register", "/oauth/revoke")
_LEVELS = {
    "read": (["read"], "Read only", "See your lists, tasks and daysheet."),
    "write": (["read", "write"], "Read & write", "Also add, edit, complete, flag and log."),
    "delete": (["read", "write", "delete"], "Read, write & delete",
               "Also permanently delete tasks, lists, groups and daysheet entries."),
}


def base_url() -> str:
    return (os.environ.get("TASKMAN_BASE_URL") or request.host_url).rstrip("/")


def _oauth_error(error: str, description: str = "", status: int = 400):
    body = {"error": error}
    if description:
        body["error_description"] = description
    return jsonify(body), status


# ─────────────────────────── CORS (bearer-token endpoints only) ───────────────────────────

@bp.before_request
def _preflight():
    if request.method == "OPTIONS" and request.path.startswith(_CORS_PREFIXES):
        return Response(status=204)


@bp.after_request
def _cors(resp):
    if request.path.startswith(_CORS_PREFIXES):
        resp.headers["Access-Control-Allow-Origin"] = "*"
        resp.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type, Mcp-Protocol-Version, Mcp-Session-Id"
        resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        resp.headers["Access-Control-Expose-Headers"] = "WWW-Authenticate"
    return resp


# ─────────────────────────── Discovery ───────────────────────────

@bp.get("/.well-known/oauth-protected-resource")
@bp.get("/.well-known/oauth-protected-resource/mcp")
def protected_resource_metadata():
    base = base_url()
    return jsonify({
        "resource": f"{base}/mcp",
        "authorization_servers": [base],
        "scopes_supported": list(mcp_oauth.SCOPES),
        "bearer_methods_supported": ["header"],
    })


@bp.get("/.well-known/oauth-authorization-server")
def authorization_server_metadata():
    base = base_url()
    return jsonify({
        "issuer": base,
        "authorization_endpoint": f"{base}/oauth/authorize",
        "token_endpoint": f"{base}/oauth/token",
        "registration_endpoint": f"{base}/oauth/register",
        "revocation_endpoint": f"{base}/oauth/revoke",
        "scopes_supported": list(mcp_oauth.SCOPES),
        "response_types_supported": ["code"],
        "grant_types_supported": ["authorization_code", "refresh_token"],
        "code_challenge_methods_supported": ["S256"],
        "token_endpoint_auth_methods_supported": ["none"],
    })


# ─────────────────────────── Dynamic client registration ───────────────────────────

@bp.post("/oauth/register")
def register():
    body = request.get_json(silent=True) or {}
    try:
        client = mcp_oauth.register_client(body)
    except ServiceError as e:
        return _oauth_error("invalid_client_metadata", str(e))
    return jsonify({
        "client_id": client["client_id"],
        "client_name": client["client_name"],
        "redirect_uris": client["redirect_uris"],
        "grant_types": ["authorization_code", "refresh_token"],
        "response_types": ["code"],
        "token_endpoint_auth_method": "none",
    }), 201


# ─────────────────────────── Authorize + consent ───────────────────────────

def _page(title: str, body: str, status: int = 200):
    html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(title)}</title>
<style>
:root{{color-scheme:light dark;--bg:#fff;--fg:#1a1a1a;--mut:#666;--bd:#ddd}}
@media(prefers-color-scheme:dark){{:root{{--bg:#16161a;--fg:#eee;--mut:#9a9aa5;--bd:#333}}}}
body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,sans-serif;display:grid;place-items:center;min-height:100vh}}
main{{width:min(420px,calc(100vw - 32px));padding:24px 0}}
label{{display:block;border:1px solid var(--bd);border-radius:10px;padding:10px 12px;margin:8px 0;cursor:pointer}}
label small{{display:block;color:var(--mut)}}
.row{{display:flex;gap:8px;margin-top:16px}}
button{{flex:1;padding:10px;border-radius:10px;border:1px solid var(--bd);background:transparent;color:var(--fg);font:inherit;cursor:pointer}}
button.primary{{background:var(--fg);color:var(--bg)}}
</style></head><body><main>{body}</main></body></html>"""
    return Response(html, status=status, mimetype="text/html")


def _validate_authorize_params(params) -> tuple[dict | None, str | None]:
    """Returns (client, error). Errors here must NOT redirect (untrusted redirect_uri)."""
    client = mcp_oauth.get_client(params.get("client_id"))
    if not client:
        return None, "Unknown client."
    if params.get("redirect_uri") not in client["redirect_uris"]:
        return None, "Redirect URI does not match the registered client."
    return client, None


def _redirect_with(redirect_uri: str, state: str | None, **extra):
    query = {**extra, **({"state": state} if state else {})}
    sep = "&" if "?" in redirect_uri else "?"
    return redirect(f"{redirect_uri}{sep}{urlencode(query)}", 302)


def _bounce_through_google():
    try:
        result = auth.begin_oauth(None)
    except ServiceError as e:
        return _page("Taskman", f"<p>{escape(str(e))}</p>", 500)
    session["oauth_state"] = result["state"]
    session["code_verifier"] = result["code_verifier"]
    # After Google sign-in the callback sends the browser back to this exact request.
    session["frontend_url"] = request.url
    return redirect(result["url"])


@bp.get("/oauth/authorize")
def authorize():
    params = request.args
    client, error = _validate_authorize_params(params)
    if error:
        return _page("Taskman", f"<p>{escape(error)}</p>", 400)

    uri, state = params["redirect_uri"], params.get("state")
    if params.get("response_type") != "code":
        return _redirect_with(uri, state, error="unsupported_response_type")
    if params.get("code_challenge_method") != "S256" or not params.get("code_challenge"):
        return _redirect_with(uri, state, error="invalid_request", error_description="PKCE S256 is required")
    try:
        requested = mcp_oauth.parse_scopes(params.get("scope"))
    except ServiceError as e:
        return _redirect_with(uri, state, error="invalid_scope", error_description=str(e))

    if not auth.is_authenticated(session):
        return _bounce_through_google()

    session["mcp_csrf"] = secrets.token_urlsafe(16)
    default = "delete" if "delete" in requested else "write" if "write" in requested else "read"
    options = "".join(
        f'<label><input type="radio" name="level" value="{key}"{" checked" if key == default else ""}> '
        f"<b>{escape(title)}</b><small>{escape(desc)}</small></label>"
        for key, (_, title, desc) in _LEVELS.items()
    )
    hidden = "".join(
        f'<input type="hidden" name="{k}" value="{escape(params.get(k, ""))}">'
        for k in ("client_id", "redirect_uri", "code_challenge", "code_challenge_method", "state", "scope", "response_type")
    )
    return _page("Connect to Taskman", f"""
<h2>Connect {escape(client["client_name"])}?</h2>
<p>Signed in as {escape(session["email"])}. Choose what this agent may do:</p>
<form method="post" action="/oauth/authorize">
<input type="hidden" name="csrf" value="{escape(session["mcp_csrf"])}">{hidden}{options}
<div class="row"><button name="decision" value="deny" type="submit">Deny</button>
<button class="primary" name="decision" value="allow" type="submit">Allow</button></div>
</form>""")


@bp.post("/oauth/authorize")
def authorize_submit():
    form = request.form
    client, error = _validate_authorize_params(form)
    if error:
        return _page("Taskman", f"<p>{escape(error)}</p>", 400)
    if not auth.is_authenticated(session):
        return _page("Taskman", "<p>Your session expired. Please start the connection again.</p>", 401)

    expected = session.pop("mcp_csrf", None)
    if not expected or not secrets.compare_digest(expected, form.get("csrf", "")):
        return _page("Taskman", "<p>Invalid or expired form. Please start the connection again.</p>", 400)

    uri, state = form["redirect_uri"], form.get("state")
    if form.get("decision") != "allow":
        return _redirect_with(uri, state, error="access_denied")
    if form.get("code_challenge_method") != "S256" or not form.get("code_challenge"):
        return _redirect_with(uri, state, error="invalid_request")

    scopes, _, _ = _LEVELS.get(form.get("level"), _LEVELS["read"])
    code = mcp_oauth.create_code(client["client_id"], session["email"], uri, form["code_challenge"], scopes)
    return _redirect_with(uri, state, code=code)


# ─────────────────────────── Token / revoke ───────────────────────────

@bp.post("/oauth/token")
def token():
    form = request.form if request.form else (request.get_json(silent=True) or {})
    grant = form.get("grant_type")
    try:
        if grant == "authorization_code":
            tokens = mcp_oauth.exchange_code(
                form.get("code"), form.get("client_id"), form.get("redirect_uri"), form.get("code_verifier"),
            )
        elif grant == "refresh_token":
            tokens = mcp_oauth.refresh(form.get("refresh_token"), form.get("client_id"))
        else:
            return _oauth_error("unsupported_grant_type")
    except ServiceError as e:
        return _oauth_error(str(e))

    resp = jsonify(tokens)
    resp.headers["Cache-Control"] = "no-store"
    return resp


@bp.post("/oauth/revoke")
def revoke():
    form = request.form if request.form else (request.get_json(silent=True) or {})
    mcp_oauth.revoke_token(form.get("token", ""))
    return Response(status=200)


# ─────────────────────────── /mcp endpoint ───────────────────────────

def _unauthorized():
    resp = jsonify({"error": "unauthorized"})
    resp.status_code = 401
    resp.headers["WWW-Authenticate"] = (
        f'Bearer resource_metadata="{base_url()}/.well-known/oauth-protected-resource"'
    )
    return resp


@bp.route("/mcp", methods=["GET", "POST", "DELETE"])
def mcp_endpoint():
    header = request.headers.get("Authorization", "")
    identity = mcp_oauth.authenticate(header[7:]) if header.lower().startswith("bearer ") else None
    if not identity:
        return _unauthorized()

    if request.method != "POST":
        # Stateless server: no SSE stream and no sessions to terminate.
        return Response(status=405, headers={"Allow": "POST"})

    body = request.get_json(silent=True)
    if body is None:
        return jsonify(mcp_tools.rpc_error(None, -32700, "parse error")), 400

    if isinstance(body, list):
        replies = [r for r in (mcp_tools.handle_message(m, identity["email"], identity["scopes"]) for m in body) if r]
        return jsonify(replies) if replies else Response(status=202)

    reply = mcp_tools.handle_message(body, identity["email"], identity["scopes"])
    return jsonify(reply) if reply else Response(status=202)


# ─────────────────────────── Connection management (session auth) ───────────────────────────

@bp.get("/api/mcp/connections")
def connections():
    if not auth.is_authenticated(session):
        return jsonify({"ok": False, "message": "not authenticated"}), 401
    return jsonify({"connections": mcp_oauth.list_connections(session["email"])})


@bp.post("/api/mcp/revoke")
def revoke_connection():
    if not auth.is_authenticated(session):
        return jsonify({"ok": False, "message": "not authenticated"}), 401
    token_id = (request.get_json(silent=True) or {}).get("id", "")
    if not mcp_oauth.revoke_connection(session["email"], token_id):
        return jsonify({"ok": False, "message": "connection not found"}), 404
    return jsonify({"ok": True, "message": ""})
