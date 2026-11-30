import json
import unittest
from unittest.mock import patch

from server import create_app
from server.services.export import EXPORT_VERSION, build_export
from server.tests.utils import (
    GROUP_1,
    NOW_DT,
    TASK_1,
    TEST_CONFIG,
    daysheet_entry,
    make_db,
    saved_db,
    task_record,
)


class BuildExportTest(unittest.TestCase):

    def test_includes_all_user_data_with_a_version_and_date(self):
        data = make_db(TASK_1, groups=[GROUP_1], daysheet=[daysheet_entry(id="e1")])

        result = build_export(data, NOW_DT)

        self.assertEqual(result["app"], "taskman")
        self.assertEqual(result["version"], EXPORT_VERSION)
        self.assertEqual(result["exportedAt"], NOW_DT)
        self.assertEqual(result["groups"], data["groups"])
        self.assertEqual(result["lists"], data["lists"])
        self.assertEqual([t["id"] for t in result["tasks"]], ["task-1"])
        self.assertEqual([e["id"] for e in result["daysheet"]], ["e1"])

    def test_tasks_always_carry_every_optional_field(self):
        legacy = {"id": "t1", "name": "Old task", "listId": "list-1", "due": None}

        result = build_export(make_db(legacy), NOW_DT)

        task = result["tasks"][0]
        self.assertEqual(task["description"], "")
        self.assertIsNone(task["doneAt"])
        self.assertFalse(task["flagged"])
        self.assertIsNone(task["recurIntervalDays"])
        self.assertIsNone(task["recurWeekdays"])

    def test_keeps_recurrence_fields(self):
        task = {**task_record(recur_interval_days=7), "recurWeekdays": None}

        self.assertEqual(build_export(make_db(task), NOW_DT)["tasks"][0]["recurIntervalDays"], 7)

    def test_only_exports_the_known_top_level_keys(self):
        data = make_db(TASK_1)
        data["googleRefreshToken"] = "secret"  # must never be exported, even if it leaked into the db

        result = build_export(data, NOW_DT)

        self.assertEqual(
            set(result), {"app", "version", "exportedAt", "groups", "lists", "tasks", "daysheet"},
        )
        self.assertNotIn("secret", json.dumps(result))


class ExportRouteTest(unittest.TestCase):

    def setUp(self):
        self.app = create_app(TEST_CONFIG)
        self.client = self.app.test_client()
        cfg = patch("server.config.load", return_value={"calendarTimezone": "UTC"})
        cfg.start()
        self.addCleanup(cfg.stop)

    def sign_in(self):
        with self.client.session_transaction() as sess:
            sess["authenticated"] = True
            sess["email"] = "user@gmail.com"

    def test_requires_a_session(self):
        res = self.client.get("/api/export")

        self.assertEqual(res.status_code, 401)

    def test_downloads_the_users_data_as_json(self):
        self.sign_in()

        with (
            saved_db(make_db(TASK_1, groups=[GROUP_1])),
            patch("server.api.today_in_timezone", return_value="2026-04-26"),
        ):
            res = self.client.get("/api/export")

        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.mimetype, "application/json")
        self.assertEqual(
            res.headers["Content-Disposition"], 'attachment; filename="taskman-2026-04-26.json"',
        )
        body = json.loads(res.get_data(as_text=True))
        self.assertEqual(body["version"], EXPORT_VERSION)
        self.assertEqual([t["id"] for t in body["tasks"]], ["task-1"])
        self.assertEqual([g["id"] for g in body["groups"]], [GROUP_1["id"]])


if __name__ == "__main__":
    unittest.main()
