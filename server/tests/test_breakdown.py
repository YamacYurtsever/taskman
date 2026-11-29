import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import anthropic

from server import create_app
from server.services import breakdown
from server.services.breakdown import generate_breakdown
from server.services.utils import ServiceError
from server.tests.utils import TEST_CONFIG, make_db, saved_db, task_record

MESSY = "need to email prof\nmaybe book room?\nbackground: due friday"
ORGANIZED = "background: due friday\n- [ ] Email prof\n- [ ] Book room"


def reply(text):
    return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)])


class BreakdownTestCase(unittest.TestCase):
    def setUp(self):
        breakdown._calls.clear()
        env = patch.dict("os.environ", {"ANTHROPIC_API_KEY": "test-key"})
        env.start()
        self.addCleanup(env.stop)
        self.client = MagicMock()
        self.client.messages.create.return_value = reply(ORGANIZED)
        factory = patch("server.services.breakdown._client", return_value=self.client)
        factory.start()
        self.addCleanup(factory.stop)
        self.db = make_db(task_record(id="t1", name="Essay", list_id="list-1", due="2026-05-01", description=MESSY))

    def run_breakdown(self, task_id="t1"):
        with saved_db(self.db):
            return generate_breakdown(task_id, "user@gmail.com")


class GenerateBreakdownTest(BreakdownTestCase):
    def test_returns_organized_text(self):
        result = self.run_breakdown()
        self.assertEqual(result, {"description": ORGANIZED, "changed": True})

    def test_sends_task_context_and_notes_to_model(self):
        self.run_breakdown()
        kwargs = self.client.messages.create.call_args.kwargs
        self.assertEqual(kwargs["model"], "claude-haiku-5-5")
        prompt = kwargs["messages"][0]["content"]
        self.assertIn("<context>\nTask: Essay", prompt)
        self.assertIn("List: List A", prompt)
        self.assertIn("Due: 2026-05-01", prompt)
        self.assertIn(f"<notes>\n{MESSY}\n</notes>", prompt)

    def test_strips_code_fences(self):
        self.client.messages.create.return_value = reply(f"```markdown\n{ORGANIZED}\n```")
        self.assertEqual(self.run_breakdown()["description"], ORGANIZED)

    def test_strips_echoed_context_lines(self):
        self.client.messages.create.return_value = reply(f"Task: Essay\nList: List A\n\n{ORGANIZED}")
        self.assertEqual(self.run_breakdown()["description"], ORGANIZED)

    def test_nothing_actionable_leaves_text_unchanged(self):
        self.client.messages.create.return_value = reply("just some prose, no steps")
        self.assertEqual(self.run_breakdown(), {"description": MESSY, "changed": False})

    def test_identical_output_is_unchanged(self):
        self.db["tasks"][0]["description"] = ORGANIZED
        self.assertFalse(self.run_breakdown()["changed"])

    def test_empty_model_output_is_an_error(self):
        self.client.messages.create.return_value = reply("   ")
        with self.assertRaisesRegex(ServiceError, "unusable"):
            self.run_breakdown()

    def test_oversized_model_output_is_an_error(self):
        self.client.messages.create.return_value = reply("- [ ] x\n" * 10_000)
        with self.assertRaisesRegex(ServiceError, "unusable"):
            self.run_breakdown()

    def test_missing_key(self):
        with patch.dict("os.environ", {"ANTHROPIC_API_KEY": ""}):
            with self.assertRaises(breakdown.NotConfigured):
                self.run_breakdown()
        self.client.messages.create.assert_not_called()

    def test_unknown_task_and_empty_or_huge_description(self):
        with self.assertRaisesRegex(ServiceError, "not found"):
            self.run_breakdown("missing")
        self.db["tasks"][0]["description"] = "  \n "
        with self.assertRaisesRegex(ServiceError, "empty"):
            self.run_breakdown()
        self.db["tasks"][0]["description"] = "x" * (breakdown.MAX_INPUT_CHARS + 1)
        with self.assertRaisesRegex(ServiceError, "too long"):
            self.run_breakdown()
        self.client.messages.create.assert_not_called()

    def test_api_failure_becomes_service_error(self):
        self.client.messages.create.side_effect = anthropic.APIConnectionError(request=MagicMock())
        with self.assertRaisesRegex(ServiceError, "AI request failed"):
            self.run_breakdown()

    def test_rate_limit(self):
        for _ in range(breakdown.RATE_LIMIT_CALLS):
            self.run_breakdown()
        with self.assertRaises(breakdown.RateLimited):
            self.run_breakdown()
        later = breakdown.time.monotonic() + breakdown.RATE_LIMIT_WINDOW_S + 10
        with patch("server.services.breakdown.time.monotonic", return_value=later):
            self.assertTrue(self.run_breakdown()["changed"])

    def test_rate_limit_is_per_user(self):
        for _ in range(breakdown.RATE_LIMIT_CALLS):
            self.run_breakdown()
        with saved_db(self.db):
            self.assertTrue(generate_breakdown("t1", "other@gmail.com")["changed"])

    def test_does_not_write_to_db(self):
        with saved_db(self.db) as saved:
            generate_breakdown("t1", "user@gmail.com")
        self.assertEqual(saved, {})


class BreakdownRouteTest(BreakdownTestCase):
    def setUp(self):
        super().setUp()
        self.http = create_app(TEST_CONFIG).test_client()
        cfg = patch("server.config.load", return_value={"calendarTimezone": "UTC"})
        cfg.start()
        self.addCleanup(cfg.stop)

    def login(self):
        with self.http.session_transaction() as sess:
            sess["authenticated"] = True
            sess["email"] = "user@gmail.com"

    def post(self):
        with saved_db(self.db):
            return self.http.post("/api/task-breakdown", json={"taskId": "t1"})

    def test_requires_auth(self):
        self.assertEqual(self.post().status_code, 401)

    def test_success(self):
        self.login()
        body = self.post().get_json()
        self.assertTrue(body["ok"])
        self.assertTrue(body["changed"])
        self.assertEqual(body["description"], ORGANIZED)

    def test_nothing_to_organize(self):
        self.login()
        self.client.messages.create.return_value = reply("prose only")
        body = self.post().get_json()
        self.assertTrue(body["ok"])
        self.assertFalse(body["changed"])
        self.assertEqual(body["message"], "nothing to organize")

    def test_error_statuses(self):
        self.login()
        with patch.dict("os.environ", {"ANTHROPIC_API_KEY": ""}):
            self.assertEqual(self.post().status_code, 503)
        self.db["tasks"][0]["description"] = ""
        self.assertEqual(self.post().status_code, 400)
        self.db["tasks"][0]["description"] = MESSY
        for _ in range(breakdown.RATE_LIMIT_CALLS):
            self.post()
        self.assertEqual(self.post().status_code, 429)

    def test_config_reports_ai_enabled(self):
        self.login()
        with (
            patch("server.services.auth.fetch_user_calendars", return_value=[]),
        ):
            self.assertTrue(self.http.get("/api/config").get_json()["aiEnabled"])
            with patch.dict("os.environ", {"ANTHROPIC_API_KEY": ""}):
                self.assertFalse(self.http.get("/api/config").get_json()["aiEnabled"])
