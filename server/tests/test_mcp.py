import base64
import hashlib
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from server import create_app
from server.services import mcp_oauth
from server.tests.utils import (
    GROUP_1,
    TEST_CONFIG,
    TODAY,
    daysheet_entry,
    list_record,
    make_db,
    saved_db,
    task_record,
)

EMAIL = "user@gmail.com"
REDIRECT = "https://claude.ai/api/mcp/auth_callback"
VERIFIER = "v" * 50
CHALLENGE = base64.urlsafe_b64encode(hashlib.sha256(VERIFIER.encode()).digest()).rstrip(b"=").decode()


class McpTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        patcher = patch.object(mcp_oauth, "STORE_PATH", Path(self.tmp.name) / "mcp_oauth.json")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.tmp.cleanup)
        cfg = patch("server.config.load", return_value={"calendarTimezone": "UTC"})
        cfg.start()
        self.addCleanup(cfg.stop)
        self.app = create_app(TEST_CONFIG)
        self.client = self.app.test_client()

    def login(self):
        with self.client.session_transaction() as sess:
            sess["authenticated"] = True
            sess["email"] = EMAIL

    def register(self):
        res = self.client.post("/oauth/register", json={"redirect_uris": [REDIRECT], "client_name": "Claude"})
        self.assertEqual(res.status_code, 201)
        return res.get_json()["client_id"]

    def authorize_params(self, client_id, **extra):
        return {
            "response_type": "code", "client_id": client_id, "redirect_uri": REDIRECT,
            "code_challenge": CHALLENGE, "code_challenge_method": "S256", "state": "st", **extra,
        }

    def grant(self, level="read"):
        """Run register → authorize → consent → token. Returns (client_id, token response)."""
        client_id = self.register()
        self.login()
        self.assertEqual(self.client.get("/oauth/authorize", query_string=self.authorize_params(client_id)).status_code, 200)
        with self.client.session_transaction() as sess:
            csrf = sess["mcp_csrf"]
        res = self.client.post("/oauth/authorize", data={
            **self.authorize_params(client_id), "csrf": csrf, "level": level, "decision": "allow",
        })
        self.assertEqual(res.status_code, 302)
        code = parse_qs(urlparse(res.headers["Location"]).query)["code"][0]
        res = self.client.post("/oauth/token", data={
            "grant_type": "authorization_code", "code": code, "client_id": client_id,
            "redirect_uri": REDIRECT, "code_verifier": VERIFIER,
        })
        self.assertEqual(res.status_code, 200)
        return client_id, res.get_json()

    def rpc(self, token, method, params=None, id=1):
        return self.client.post(
            "/mcp", json={"jsonrpc": "2.0", "id": id, "method": method, "params": params or {}},
            headers={"Authorization": f"Bearer {token}"},
        )

    def call(self, token, name, args=None):
        res = self.rpc(token, "tools/call", {"name": name, "arguments": args or {}})
        self.assertEqual(res.status_code, 200)
        return res.get_json()


class DiscoveryTest(McpTestCase):
    def test_metadata_documents(self):
        pr = self.client.get("/.well-known/oauth-protected-resource").get_json()
        as_ = self.client.get("/.well-known/oauth-authorization-server").get_json()
        self.assertTrue(pr["resource"].endswith("/mcp"))
        self.assertEqual(pr["authorization_servers"], [as_["issuer"]])
        self.assertEqual(as_["code_challenge_methods_supported"], ["S256"])
        self.assertEqual(self.client.get("/.well-known/oauth-protected-resource/mcp").status_code, 200)

    def test_mcp_requires_bearer_token_and_advertises_metadata(self):
        res = self.client.post("/mcp", json={})
        self.assertEqual(res.status_code, 401)
        self.assertIn("resource_metadata=", res.headers["WWW-Authenticate"])
        self.assertEqual(self.rpc("bogus", "ping").status_code, 401)

    def test_preflight_has_cors_headers(self):
        res = self.client.options("/oauth/token")
        self.assertEqual(res.status_code, 204)
        self.assertEqual(res.headers["Access-Control-Allow-Origin"], "*")


class RegistrationTest(McpTestCase):
    def test_rejects_bad_redirect_uris(self):
        for uris in ([], ["http://evil.com/cb"], ["javascript:alert(1)"], "nope"):
            res = self.client.post("/oauth/register", json={"redirect_uris": uris})
            self.assertEqual(res.status_code, 400, uris)

    def test_accepts_loopback_http_and_custom_scheme(self):
        for uri in ("http://127.0.0.1:3000/cb", "http://localhost/cb", "claude://callback"):
            res = self.client.post("/oauth/register", json={"redirect_uris": [uri]})
            self.assertEqual(res.status_code, 201, uri)


class AuthorizeTest(McpTestCase):
    def test_unknown_client_or_redirect_does_not_redirect(self):
        self.login()
        res = self.client.get("/oauth/authorize", query_string=self.authorize_params("nope"))
        self.assertEqual(res.status_code, 400)
        client_id = self.register()
        res = self.client.get("/oauth/authorize", query_string={**self.authorize_params(client_id), "redirect_uri": "https://evil.com/"})
        self.assertEqual(res.status_code, 400)

    def test_requires_pkce(self):
        client_id = self.register()
        params = {**self.authorize_params(client_id), "code_challenge_method": "plain"}
        res = self.client.get("/oauth/authorize", query_string=params)
        self.assertEqual(res.status_code, 302)
        self.assertIn("error=invalid_request", res.headers["Location"])

    def test_unauthenticated_user_is_sent_to_google_and_back(self):
        client_id = self.register()
        with patch("server.services.auth.begin_oauth", return_value={
            "url": "https://accounts.google.com/auth", "state": "s", "code_verifier": "cv", "frontend_url": "x",
        }):
            res = self.client.get("/oauth/authorize", query_string=self.authorize_params(client_id))
        self.assertEqual(res.status_code, 302)
        self.assertEqual(res.headers["Location"], "https://accounts.google.com/auth")
        with self.client.session_transaction() as sess:
            self.assertIn("/oauth/authorize?", sess["frontend_url"])

    def test_deny_returns_access_denied(self):
        client_id = self.register()
        self.login()
        self.client.get("/oauth/authorize", query_string=self.authorize_params(client_id))
        with self.client.session_transaction() as sess:
            csrf = sess["mcp_csrf"]
        res = self.client.post("/oauth/authorize", data={**self.authorize_params(client_id), "csrf": csrf, "decision": "deny"})
        self.assertIn("error=access_denied", res.headers["Location"])
        self.assertIn("state=st", res.headers["Location"])

    def test_consent_requires_valid_csrf(self):
        client_id = self.register()
        self.login()
        self.client.get("/oauth/authorize", query_string=self.authorize_params(client_id))
        res = self.client.post("/oauth/authorize", data={**self.authorize_params(client_id), "csrf": "wrong", "decision": "allow"})
        self.assertEqual(res.status_code, 400)


class TokenTest(McpTestCase):
    def test_full_flow_grants_selected_scopes(self):
        for level, scopes in (("read", ["read"]), ("write", ["read", "write"]), ("delete", ["read", "write", "delete"])):
            _, tokens = self.grant(level)
            self.assertEqual(tokens["scope"].split(), scopes)

    def test_code_is_single_use_and_pkce_verified(self):
        client_id = self.register()
        self.login()
        code = mcp_oauth.create_code(client_id, EMAIL, REDIRECT, CHALLENGE, ["read"])
        base = {"grant_type": "authorization_code", "code": code, "client_id": client_id, "redirect_uri": REDIRECT}

        bad = self.client.post("/oauth/token", data={**base, "code_verifier": "wrong" * 10})
        self.assertEqual(bad.get_json()["error"], "invalid_grant")
        # A failed redemption still burns the code.
        again = self.client.post("/oauth/token", data={**base, "code_verifier": VERIFIER})
        self.assertEqual(again.get_json()["error"], "invalid_grant")

    def test_code_bound_to_redirect_uri(self):
        client_id = self.register()
        code = mcp_oauth.create_code(client_id, EMAIL, REDIRECT, CHALLENGE, ["read"])
        res = self.client.post("/oauth/token", data={
            "grant_type": "authorization_code", "code": code, "client_id": client_id,
            "redirect_uri": "https://other/", "code_verifier": VERIFIER,
        })
        self.assertEqual(res.status_code, 400)

    def test_refresh_rotates_and_invalidates_old_tokens(self):
        client_id, tokens = self.grant("write")
        res = self.client.post("/oauth/token", data={
            "grant_type": "refresh_token", "refresh_token": tokens["refresh_token"], "client_id": client_id,
        })
        self.assertEqual(res.status_code, 200)
        new = res.get_json()
        self.assertNotEqual(new["access_token"], tokens["access_token"])
        self.assertEqual(new["scope"], "read write")
        self.assertEqual(self.rpc(tokens["access_token"], "ping").status_code, 401)
        self.assertEqual(self.rpc(new["access_token"], "ping").status_code, 200)
        replay = self.client.post("/oauth/token", data={
            "grant_type": "refresh_token", "refresh_token": tokens["refresh_token"], "client_id": client_id,
        })
        self.assertEqual(replay.status_code, 400)

    def test_expired_access_token_is_rejected(self):
        _, tokens = self.grant()
        with patch("server.services.mcp_oauth.time.time", return_value=time.time() + mcp_oauth.ACCESS_TTL + 5):
            self.assertEqual(self.rpc(tokens["access_token"], "ping").status_code, 401)

    def test_tokens_are_stored_hashed(self):
        _, tokens = self.grant()
        raw = mcp_oauth.STORE_PATH.read_text()
        self.assertNotIn(tokens["access_token"], raw)
        self.assertNotIn(tokens["refresh_token"], raw)

    def test_revoke_endpoint(self):
        _, tokens = self.grant()
        self.assertEqual(self.client.post("/oauth/revoke", data={"token": tokens["access_token"]}).status_code, 200)
        self.assertEqual(self.rpc(tokens["access_token"], "ping").status_code, 401)
        self.assertEqual(self.client.post("/oauth/revoke", data={"token": "unknown"}).status_code, 200)

    def test_unsupported_grant(self):
        self.assertEqual(self.client.post("/oauth/token", data={"grant_type": "password"}).status_code, 400)


class ConnectionsTest(McpTestCase):
    def test_list_and_revoke_connection(self):
        _, tokens = self.grant("write")
        conns = self.client.get("/api/mcp/connections").get_json()["connections"]
        self.assertEqual(len(conns), 1)
        self.assertEqual(conns[0]["clientName"], "Claude")
        self.assertEqual(conns[0]["scopes"], ["read", "write"])

        res = self.client.post("/api/mcp/revoke", json={"id": conns[0]["id"]})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(self.rpc(tokens["access_token"], "ping").status_code, 401)
        self.assertEqual(self.client.post("/api/mcp/revoke", json={"id": conns[0]["id"]}).status_code, 404)

    def test_requires_session_and_scopes_to_own_user(self):
        self.assertEqual(self.client.get("/api/mcp/connections").status_code, 401)
        self.assertEqual(self.client.post("/api/mcp/revoke", json={"id": "x"}).status_code, 401)
        self.grant()
        with self.client.session_transaction() as sess:
            sess["email"] = "other@gmail.com"
        self.assertEqual(self.client.get("/api/mcp/connections").get_json()["connections"], [])


class ProtocolTest(McpTestCase):
    def test_initialize_ping_and_notification(self):
        _, tokens = self.grant()
        t = tokens["access_token"]
        init = self.rpc(t, "initialize", {"protocolVersion": "2025-06-18"}).get_json()
        self.assertEqual(init["result"]["protocolVersion"], "2025-06-18")
        self.assertIn("tools", init["result"]["capabilities"])
        self.assertEqual(self.rpc(t, "ping").get_json()["result"], {})
        res = self.client.post("/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"},
                               headers={"Authorization": f"Bearer {t}"})
        self.assertEqual(res.status_code, 202)

    def test_unknown_method_and_tool_and_bad_json(self):
        _, tokens = self.grant()
        t = tokens["access_token"]
        self.assertEqual(self.rpc(t, "nope").get_json()["error"]["code"], -32601)
        self.assertEqual(self.rpc(t, "tools/call", {"name": "nope"}).get_json()["error"]["code"], -32602)
        res = self.client.post("/mcp", data="not json", content_type="application/json",
                               headers={"Authorization": f"Bearer {t}"})
        self.assertEqual(res.status_code, 400)

    def test_batch_and_get(self):
        _, tokens = self.grant()
        h = {"Authorization": f"Bearer {tokens['access_token']}"}
        res = self.client.post("/mcp", json=[
            {"jsonrpc": "2.0", "id": 1, "method": "ping"},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
        ], headers=h)
        self.assertEqual(len(res.get_json()), 1)
        self.assertEqual(self.client.get("/mcp", headers=h).status_code, 405)

    def test_tools_list_only_advertises_granted_scopes(self):
        names = {}
        for level in ("read", "write", "delete"):
            _, tokens = self.grant(level)
            listed = self.rpc(tokens["access_token"], "tools/list").get_json()["result"]["tools"]
            names[level] = {t["name"] for t in listed}
        self.assertIn("list_tasks", names["read"])
        self.assertNotIn("add_task", names["read"])
        self.assertIn("add_task", names["write"])
        self.assertNotIn("delete_task", names["write"])
        self.assertIn("delete_task", names["delete"])
        self.assertTrue(names["read"] < names["write"] < names["delete"])


class ToolTest(McpTestCase):
    def setUp(self):
        super().setUp()
        self.db = make_db(
            task_record(id="t1", name="Task A", list_id="list-1", due="2026-05-01"),
            task_record(id="t2", name="Done B", list_id="list-2", done_at="2026-04-25T01:00:00Z"),
            groups=[GROUP_1],
            lists=[list_record(id="list-1", name="List A", group_id="group-1"), list_record(id="list-2", name="List B")],
            daysheet=[daysheet_entry(id="e1", datetime=f"{TODAY}T10:00:00Z", list_id="list-1", text="hello")],
        )
        self.tokens = {level: self.grant(level)[1]["access_token"] for level in ("read", "write", "delete")}

    def text(self, reply):
        return reply["result"]["content"][0]["text"]

    def test_read_tools(self):
        t = self.tokens["read"]
        with saved_db(self.db):
            lists = json.loads(self.text(self.call(t, "list_lists")))
            self.assertEqual(lists["groups"], ["Group"])
            self.assertEqual({l["name"]: l["pendingTasks"] for l in lists["lists"]}, {"List A": 1, "List B": 0})

            pending = json.loads(self.text(self.call(t, "list_tasks")))["tasks"]
            self.assertEqual([x["id"] for x in pending], ["t1"])
            self.assertEqual(pending[0]["group"], "Group")
            done = json.loads(self.text(self.call(t, "list_tasks", {"status": "done"})))["tasks"]
            self.assertEqual([x["id"] for x in done], ["t2"])
            due = json.loads(self.text(self.call(t, "list_tasks", {"dueOnOrBefore": "2026-04-30"})))["tasks"]
            self.assertEqual(due, [])

            task = json.loads(self.text(self.call(t, "get_task", {"taskId": "t1"})))
            self.assertEqual(task["name"], "Task A")
            sheet = json.loads(self.text(self.call(t, "get_daysheet", {"date": TODAY})))
            self.assertEqual(sheet["entries"][0]["text"], "hello")

    def test_tool_errors_are_reported_not_raised(self):
        with saved_db(self.db):
            reply = self.call(self.tokens["read"], "get_task", {"taskId": "missing"})
        self.assertTrue(reply["result"]["isError"])
        self.assertIn("not found", self.text(reply))

    def test_write_tools_blocked_without_write_scope(self):
        with saved_db(self.db) as saved:
            reply = self.call(self.tokens["read"], "add_task", {"list": "List A", "name": "X"})
            self.assertTrue(reply["result"]["isError"])
            self.assertIn("permission denied", self.text(reply))
            self.assertEqual(saved, {})  # nothing written

    def test_delete_tools_blocked_without_delete_scope(self):
        for name, args in (
            ("delete_task", {"taskId": "t1"}), ("delete_list", {"list": "List A"}),
            ("delete_group", {"group": "Group"}), ("delete_daysheet_entry", {"id": "e1"}),
        ):
            with saved_db(self.db) as saved:
                reply = self.call(self.tokens["write"], name, args)
                self.assertTrue(reply["result"]["isError"], name)
                self.assertIn("permission denied", self.text(reply))
                self.assertEqual(saved, {}, name)

    def test_write_tools(self):
        t = self.tokens["write"]
        with saved_db(self.db) as saved:
            self.assertFalse(self.call(t, "add_task", {"list": "List A", "name": "New", "due": "2026-06-01"})["result"]["isError"])
            self.assertIn("New", [x["name"] for x in saved["tasks"]])

        with saved_db(self.db) as saved:
            self.call(t, "add_task", {"list": "List A", "name": "Gym", "due": "2026-06-01", "recurWeekdays": [0, 3]})
            self.assertEqual(saved["tasks"][-1]["recurWeekdays"], [0, 3])

        with saved_db(self.db) as saved:
            reply = self.call(t, "edit_task", {"taskId": "t1", "recurWeekdays": [2]})
            self.assertFalse(reply["result"]["isError"])
            self.assertEqual(saved["tasks"][0]["recurWeekdays"], [2])

        with saved_db(self.db) as saved:
            self.call(t, "edit_task", {"taskId": "t1", "due": None})
            self.assertEqual(saved["tasks"][0]["name"], "Task A")
            self.assertIsNone(saved["tasks"][0]["due"])

        with saved_db(self.db) as saved:
            self.call(t, "edit_task", {"taskId": "t1", "name": "Renamed"})
            self.assertEqual(saved["tasks"][0]["name"], "Renamed")
            self.assertEqual(saved["tasks"][0]["due"], "2026-05-01")

        with saved_db(self.db) as saved:
            self.call(t, "complete_task", {"taskId": "t1"})
            self.assertTrue(saved["tasks"][0]["doneAt"])
            self.assertEqual(saved["daysheet"][-1]["type"], "done")

        with saved_db(self.db) as saved:
            self.call(t, "flag_task", {"taskId": "t1", "flagged": True})
            self.assertTrue(saved["tasks"][0]["flagged"])
            self.assertTrue(self.call(t, "flag_task", {"taskId": "t1", "flagged": "yes"})["result"]["isError"])

        with saved_db(self.db) as saved:
            self.call(t, "set_task_description", {"taskId": "t1", "description": "- [ ] a"})
            self.assertEqual(saved["tasks"][0]["description"], "- [ ] a")

        with saved_db(self.db) as saved:
            self.call(t, "log_entry", {"list": "List A", "text": "did stuff"})
            self.assertEqual(saved["daysheet"][-1]["text"], "did stuff")

        with saved_db(self.db) as saved:
            self.call(t, "continue_task", {"taskId": "t1"})
            self.assertEqual(saved["daysheet"][-1]["type"], "continue")

        with saved_db(self.db):
            self.assertTrue(self.call(t, "skip_task", {"taskId": "t1"})["result"]["isError"])  # not recurring

    def test_delete_tools(self):
        t = self.tokens["delete"]
        with saved_db(self.db) as saved:
            self.call(t, "delete_task", {"taskId": "t1"})
            self.assertEqual([x["id"] for x in saved["tasks"]], ["t2"])
        with saved_db(self.db) as saved:
            self.call(t, "delete_list", {"list": "List A"})
            self.assertEqual([l["name"] for l in saved["lists"]], ["List B"])
            self.assertEqual([x["id"] for x in saved["tasks"]], ["t2"])
        with saved_db(self.db) as saved:
            self.call(t, "delete_group", {"group": "Group"})
            self.assertEqual(saved["groups"], [])
            self.assertIsNone(saved["lists"][0]["groupId"])
        with saved_db(self.db) as saved:
            self.call(t, "delete_daysheet_entry", {"id": "e1"})
            self.assertEqual(saved["daysheet"], [])
        with saved_db(self.db):
            self.assertTrue(self.call(t, "delete_daysheet_entry", {"id": "nope"})["result"]["isError"])
            self.assertTrue(self.call(t, "delete_list", {"list": "nope"})["result"]["isError"])


class ScopeParsingTest(unittest.TestCase):
    def test_parse_scopes(self):
        self.assertEqual(mcp_oauth.parse_scopes(None), ["read"])
        self.assertEqual(mcp_oauth.parse_scopes("write"), ["read", "write"])
        self.assertEqual(mcp_oauth.parse_scopes("delete"), ["read", "write", "delete"])
        with self.assertRaises(Exception):
            mcp_oauth.parse_scopes("admin")
