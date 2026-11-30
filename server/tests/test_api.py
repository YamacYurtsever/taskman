import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from server import create_app
from server.constants import DaysheetEntryType
from server.tests.utils import (
    GROUP_1,
    LIST_1,
    LIST_2,
    NOW_DT,
    TASK_1,
    TASK_DONE,
    TEST_CONFIG,
    TODAY,
    daysheet_entry,
    db_record,
    make_db,
    saved_db,
    saved_config,
    task_record,
)


class ApiTest(unittest.TestCase):

    def setUp(self):
        self.app = create_app(TEST_CONFIG)
        self.client = self.app.test_client()
        self.config_patcher = patch("server.config.load", return_value={"calendarTimezone": "UTC"})
        self.config_patcher.start()
        with self.client.session_transaction() as sess:
            sess["authenticated"] = True
            sess["email"] = "user@gmail.com"

    def tearDown(self):
        self.config_patcher.stop()

    # ─────────────────────────── Helpers ───────────────────────────

    def post(self, path, body):
        return self.client.post(path, json=body)

    def assert_ok(self, response):
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()["ok"])

    def assert_error(self, response, contains=None):
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.get_json()["ok"])

        if contains is not None:
            self.assertIn(contains, response.get_json()["message"])

    # ─────────────────────────── Config / State ───────────────────────────

    def test_get_config_returns_calendar_url(self):
        cfg = {
            "calendars": [{"id": "calendar-id", "color": "#3366ff"}],
            "calendarTimezone": "Australia/Sydney",
        }

        with patch("server.config.load", return_value=cfg):
            res = self.client.get("/api/config")

        self.assertEqual(res.status_code, 200)
        self.assertIn("calendarUrl", res.get_json())
        self.assertEqual(res.get_json()["calendarTimezone"], "Australia/Sydney")
        self.assertIn("calendar-id", res.get_json()["calendarUrl"])
        self.assertIn("Australia/Sydney", res.get_json()["calendarUrl"])

    def test_get_config_treats_null_calendar_values_as_unset(self):
        cfg = {
            "calendars": None,
            "calendarTimezone": None,
            "googleRefreshToken": None,
        }

        with patch("server.config.load", return_value=cfg):
            res = self.client.get("/api/config")

        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["calendarTimezone"], "UTC")
        self.assertEqual(res.get_json()["calendarUrl"], "")

    def test_set_timezone_updates_user_config(self):
        cfg = {"calendarTimezone": "UTC"}

        with (
            saved_config(cfg) as saved,
            patch("server.db.load", return_value=make_db()),
            patch("server.db.save"),
        ):
            res = self.post("/api/config/timezone", {"timezone": "Australia/Sydney"})

        self.assert_ok(res)
        self.assertEqual(saved["calendarTimezone"], "Australia/Sydney")

    def test_get_config_returns_accent_color(self):
        cfg = {"calendarTimezone": "UTC", "accentColor": "#ff8800"}

        with patch("server.config.load", return_value=cfg):
            res = self.client.get("/api/config")

        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["accentColor"], "#ff8800")

    def test_get_config_treats_missing_accent_color_as_none(self):
        with patch("server.config.load", return_value={"calendarTimezone": "UTC"}):
            res = self.client.get("/api/config")

        self.assertEqual(res.status_code, 200)
        self.assertIsNone(res.get_json()["accentColor"])

    def test_set_accent_color_updates_user_config(self):
        cfg = {"accentColor": None}

        with saved_config(cfg) as saved:
            res = self.post("/api/config/accent-color", {"accentColor": "#5B6CFF"})

        self.assert_ok(res)
        self.assertEqual(saved["accentColor"], "#5b6cff")

    def test_get_config_returns_due_colors(self):
        cfg = {"calendarTimezone": "UTC", "pastColor": "#aa0000", "todayColor": "#00aa00"}

        with patch("server.config.load", return_value=cfg):
            body = self.client.get("/api/config").get_json()

        self.assertEqual(body["pastColor"], "#aa0000")
        self.assertEqual(body["todayColor"], "#00aa00")

    def test_get_config_treats_missing_due_colors_as_none(self):
        with patch("server.config.load", return_value={"calendarTimezone": "UTC"}):
            body = self.client.get("/api/config").get_json()

        self.assertIsNone(body["pastColor"])
        self.assertIsNone(body["todayColor"])

    def test_set_due_color_updates_the_right_key(self):
        for which, key, other in (("past", "pastColor", "todayColor"), ("today", "todayColor", "pastColor")):
            cfg = {"pastColor": None, "todayColor": None}

            with saved_config(cfg) as saved:
                res = self.post("/api/config/due-color", {"which": which, "color": "#AABBCC"})

            self.assert_ok(res)
            self.assertEqual(saved[key], "#aabbcc")
            self.assertIsNone(saved[other])

    def test_set_due_color_clears_when_null(self):
        cfg = {"pastColor": "#aa0000", "todayColor": None}

        with saved_config(cfg) as saved:
            res = self.post("/api/config/due-color", {"which": "past", "color": None})

        self.assert_ok(res)
        self.assertIsNone(saved["pastColor"])

    def test_set_due_color_rejects_bad_input(self):
        for body, message in (
            ({"which": "future", "color": "#aabbcc"}, "which must be"),
            ({"color": "#aabbcc"}, "which must be"),
            ({"which": "past", "color": "red"}, "invalid color"),
        ):
            with saved_config({"pastColor": None}) as saved:
                res = self.post("/api/config/due-color", body)

            self.assert_error(res, message)
            self.assertEqual(saved, {})

    def test_set_accent_color_rejects_invalid_hex(self):
        cfg = {"accentColor": None}

        with saved_config(cfg) as saved:
            res = self.post("/api/config/accent-color", {"accentColor": "blue"})

        self.assert_error(res, "invalid color")
        self.assertIsNone(saved.get("accentColor"))

    def test_set_accent_color_clears_when_null(self):
        cfg = {"accentColor": "#5b6cff"}

        with saved_config(cfg) as saved:
            res = self.post("/api/config/accent-color", {"accentColor": None})

        self.assert_ok(res)
        self.assertIsNone(saved["accentColor"])

    def test_get_state_returns_db_state(self):
        with saved_db(make_db(TASK_1, TASK_DONE, groups=[GROUP_1])):
            res = self.client.get("/api/state")

        self.assertEqual(res.status_code, 200)

        body = res.get_json()
        self.assertEqual(len(body["groups"]), 1)
        self.assertEqual(len(body["lists"]), 2)
        self.assertEqual(len(body["tasks"]), 2)
        self.assertIn("today", body)

    # ─────────────────────────── Daysheet Reads ───────────────────────────

    def test_get_daysheet_returns_entries_for_date(self):
        today_entry = daysheet_entry(
            id="entry-1",
            datetime="2026-04-26T10:30:00Z",
            text="Today entry",
        )
        yesterday_entry = daysheet_entry(
            id="entry-2",
            datetime="2026-04-25T09:00:00Z",
            text="Yesterday entry",
        )

        data = make_db(
            TASK_1,
            groups=[GROUP_1],
            lists=[{**LIST_1, "groupId": "group-1"}, LIST_2],
            daysheet=[today_entry, yesterday_entry],
        )

        with saved_db(data):
            res = self.client.get("/api/daysheet?date=2026-04-26")

        self.assertEqual(res.status_code, 200)

        body = res.get_json()
        self.assertEqual(body["date"], "2026-04-26")
        self.assertEqual(len(body["entries"]), 1)

        entry = body["entries"][0]
        self.assertEqual(entry["text"], "Today entry")
        self.assertEqual(entry["localTime"], "10:30")
        self.assertEqual(entry["listName"], "List A")
        self.assertEqual(entry["sectionId"], "group:group-1")
        self.assertEqual(entry["sectionName"], "Group")
        self.assertTrue(entry["inGroup"])

    def test_get_daysheet_keeps_entries_for_deleted_list(self):
        entry = daysheet_entry(
            id="entry-1",
            datetime="2026-04-26T10:30:00Z",
            list_id="list-gone",
            text="Finished old task",
        )

        data = make_db(daysheet=[entry])

        with saved_db(data):
            res = self.client.get("/api/daysheet?date=2026-04-26")

        self.assertEqual(res.status_code, 200)

        body = res.get_json()
        self.assertEqual(len(body["entries"]), 1)

        returned = body["entries"][0]
        self.assertEqual(returned["text"], "Finished old task")
        self.assertEqual(returned["listName"], "Deleted list")
        self.assertEqual(returned["sectionName"], "Deleted list")

    def test_get_daysheet_rejects_invalid_date(self):
        with saved_db(make_db()):
            res = self.client.get("/api/daysheet?date=not-a-date")

        self.assertEqual(res.status_code, 400)

    def test_get_daysheet_includes_pinned_sections_with_no_entries(self):
        pinned_list = {**LIST_1, "pinned": True}
        data = make_db(lists=[pinned_list, LIST_2])

        with saved_db(data):
            res = self.client.get("/api/daysheet?date=2026-04-26")

        body = res.get_json()
        self.assertEqual(len(body["entries"]), 0)
        self.assertEqual(len(body["pinnedSections"]), 1)
        self.assertEqual(body["pinnedSections"][0]["sectionId"], "list:list-1")
        self.assertEqual(body["pinnedSections"][0]["sectionName"], "List A")
        self.assertFalse(body["pinnedSections"][0]["inGroup"])

    def test_get_daysheet_excludes_pinned_section_when_it_has_entries(self):
        pinned_list = {**LIST_1, "pinned": True}
        entry = daysheet_entry(datetime="2026-04-26T10:00:00Z")
        data = make_db(lists=[pinned_list, LIST_2], daysheet=[entry])

        with saved_db(data):
            res = self.client.get("/api/daysheet?date=2026-04-26")

        body = res.get_json()
        self.assertEqual(len(body["entries"]), 1)
        self.assertEqual(len(body["pinnedSections"]), 0)

    def test_get_daysheet_unpinned_list_not_in_pinned_sections(self):
        data = make_db()

        with saved_db(data):
            res = self.client.get("/api/daysheet?date=2026-04-26")

        body = res.get_json()
        self.assertEqual(body["pinnedSections"], [])

    # ─────────────────────────── Task Routes ───────────────────────────

    def test_add_task(self):
        with (
            saved_db(make_db()) as saved,
            patch("server.db.new_id", return_value="task-new"),
        ):
            res = self.post("/api/add", {
                "list": "List A",
                "name": "New task",
                "due": "2026-05-01",
            })

        self.assert_ok(res)

        task = saved["tasks"][0]
        self.assertEqual(task["id"], "task-new")
        self.assertEqual(task["name"], "New task")
        self.assertEqual(task["due"], "2026-05-01")

    def test_add_task_allows_duplicate_name(self):
        with (
            saved_db(make_db(TASK_1)) as saved,
            patch("server.db.new_id", return_value="task-2"),
        ):
            res = self.post("/api/add", {
                "list": "List A",
                "name": "Task A",
            })

        self.assert_ok(res)
        self.assertEqual([t["name"] for t in saved["tasks"]], ["Task A", "Task A"])

    def test_add_series(self):
        with (
            saved_db(make_db()) as saved,
            patch("server.db.new_id", side_effect=[f"id-{i}" for i in range(5)]),
        ):
            res = self.post("/api/add-series", {
                "list": "List A",
                "name": "LEC 01",
                "startDue": "2026-05-04",
                "intervalDays": 7,
                "count": 5,
            })

        self.assert_ok(res)

        names = [t["name"] for t in saved["tasks"]]
        dues = [t["due"] for t in saved["tasks"]]
        self.assertEqual(names, ["LEC 01", "LEC 02", "LEC 03", "LEC 04", "LEC 05"])
        self.assertEqual(dues, ["2026-05-04", "2026-05-11", "2026-05-18", "2026-05-25", "2026-06-01"])

    def test_add_series_rejects_non_positive_count(self):
        with saved_db(make_db()):
            res = self.post("/api/add-series", {
                "list": "List A",
                "name": "LEC 01",
                "startDue": "2026-05-04",
                "intervalDays": 7,
                "count": 0,
            })

        self.assert_error(res, "count must be a positive integer")

    def test_edit_task_renames_task(self):
        with saved_db(make_db(TASK_1)) as saved:
            res = self.post("/api/edit", {
                "taskId": "task-1",
                "newName": "Renamed task",
            })

        self.assert_ok(res)
        self.assertEqual(saved["tasks"][0]["name"], "Renamed task")

    def test_edit_task_sets_due(self):
        with saved_db(make_db(TASK_1)) as saved:
            res = self.post("/api/edit", {
                "taskId": "task-1",
                "newName": "Task A",
                "due": "2026-05-15",
            })

        self.assert_ok(res)
        self.assertEqual(saved["tasks"][0]["due"], "2026-05-15")

    def test_edit_task_clears_due(self):
        task = task_record(due="2026-05-01")

        with saved_db(make_db(task)) as saved:
            res = self.post("/api/edit", {
                "taskId": "task-1",
                "newName": "Task A",
                "due": None,
            })

        self.assert_ok(res)
        self.assertIsNone(saved["tasks"][0]["due"])

    def test_edit_task_preserves_due_when_due_key_missing(self):
        task = task_record(due="2026-05-01")

        with saved_db(make_db(task)) as saved:
            res = self.post("/api/edit", {
                "taskId": "task-1",
                "newName": "Renamed task",
            })

        self.assert_ok(res)
        self.assertEqual(saved["tasks"][0]["due"], "2026-05-01")

    def test_edit_task_allows_duplicate_name(self):
        task_2 = task_record(id="task-2", name="Task B", list_id="list-1")

        with saved_db(make_db(TASK_1, task_2)) as saved:
            res = self.post("/api/edit", {
                "taskId": "task-1",
                "newName": "Task B",
            })

        self.assert_ok(res)
        self.assertEqual([t["name"] for t in saved["tasks"]], ["Task B", "Task B"])

    def test_edit_task_rejects_missing_task(self):
        with saved_db(make_db()):
            res = self.post("/api/edit", {
                "taskId": "ghost-id",
                "newName": "New name",
            })

        self.assert_error(res, "not found")

    def test_add_task_with_recur_interval(self):
        with (
            saved_db(make_db()) as saved,
            patch("server.db.new_id", return_value="task-new"),
        ):
            res = self.post("/api/add", {
                "list": "List A",
                "name": "New task",
                "recurIntervalDays": 7,
            })

        self.assert_ok(res)
        self.assertEqual(saved["tasks"][0]["recurIntervalDays"], 7)

    def test_add_task_with_recur_weekdays(self):
        with (
            saved_db(make_db()) as saved,
            patch("server.db.new_id", return_value="task-new"),
        ):
            res = self.post("/api/add", {
                "list": "List A",
                "name": "Gym",
                "due": "2026-04-20",
                "recurWeekdays": [4, 0],
            })

        self.assert_ok(res)
        self.assertEqual(saved["tasks"][0]["recurWeekdays"], [0, 4])

    def test_add_task_rejects_interval_and_weekdays_together(self):
        with saved_db(make_db()):
            res = self.post("/api/add", {
                "list": "List A",
                "name": "Gym",
                "recurIntervalDays": 7,
                "recurWeekdays": [0],
            })

        self.assert_error(res, "not both")

    def test_edit_task_sets_recur_weekdays_via_either_field(self):
        task = task_record(recur_interval_days=7)

        with saved_db(make_db(task)) as saved:
            res = self.post("/api/edit", {"taskId": "task-1", "newName": "Task A", "recurWeekdays": [1]})

        self.assert_ok(res)
        self.assertEqual(saved["tasks"][0]["recurWeekdays"], [1])
        self.assertIsNone(saved["tasks"][0]["recurIntervalDays"])

    def test_add_series_on_weekdays(self):
        with (
            saved_db(make_db()) as saved,
            patch("server.db.new_id", side_effect=["a", "b"]),
        ):
            res = self.post("/api/add-series", {
                "list": "List A",
                "name": "LEC 01",
                "startDue": "2026-04-20",
                "count": 2,
                "weekdays": [0, 2],
            })

        self.assert_ok(res)
        self.assertEqual([t["due"] for t in saved["tasks"]], ["2026-04-20", "2026-04-22"])

    def test_edit_task_sets_recur_interval(self):
        with saved_db(make_db(TASK_1)) as saved:
            res = self.post("/api/edit", {
                "taskId": "task-1",
                "newName": "Task A",
                "recurIntervalDays": 7,
            })

        self.assert_ok(res)
        self.assertEqual(saved["tasks"][0]["recurIntervalDays"], 7)

    def test_edit_task_clears_recur_interval(self):
        task = task_record(recur_interval_days=7)

        with saved_db(make_db(task)) as saved:
            res = self.post("/api/edit", {
                "taskId": "task-1",
                "newName": "Task A",
                "recurIntervalDays": None,
            })

        self.assert_ok(res)
        self.assertIsNone(saved["tasks"][0]["recurIntervalDays"])

    def test_delete_task(self):
        with saved_db(make_db(TASK_1)) as saved:
            res = self.post("/api/delete", {
                "taskId": "task-1",
            })

        self.assert_ok(res)
        self.assertEqual(saved["tasks"], [])

    def test_delete_task_rejects_missing_task(self):
        with saved_db(make_db()):
            res = self.post("/api/delete", {
                "taskId": "ghost-id",
            })

        self.assert_error(res, "not found")

    def test_duplicate_task(self):
        task = task_record(due="2026-05-01", description="Existing notes")

        with (
            saved_db(make_db(task)) as saved,
            patch("server.db.new_id", return_value="task-2"),
        ):
            res = self.post("/api/duplicate", {
                "taskId": "task-1",
            })

        self.assert_ok(res)

        duplicated = saved["tasks"][1]
        self.assertEqual(duplicated["id"], "task-2")
        self.assertEqual(duplicated["name"], "Task A Copied")
        self.assertEqual(duplicated["due"], "2026-05-01")
        self.assertIsNone(duplicated["doneAt"])
        self.assertEqual(duplicated["description"], "Existing notes")

    def test_duplicate_task_rejects_missing_task(self):
        with saved_db(make_db()):
            res = self.post("/api/duplicate", {
                "taskId": "ghost-id",
            })

        self.assert_error(res, "not found")

    def test_move_task(self):
        with saved_db(make_db(TASK_1)) as saved:
            res = self.post("/api/move-task", {
                "taskId": "task-1",
                "newList": "List B",
            })

        self.assert_ok(res)
        self.assertEqual(saved["tasks"][0]["listId"], "list-2")

    def test_move_task_allows_duplicate_in_destination(self):
        duplicate = task_record(id="task-2", name="Task A", list_id="list-2")

        with saved_db(make_db(TASK_1, duplicate)) as saved:
            res = self.post("/api/move-task", {
                "taskId": "task-1",
                "newList": "List B",
            })

        self.assert_ok(res)
        self.assertEqual(saved["tasks"][0]["listId"], "list-2")

    def test_done_task(self):
        with (
            saved_db(make_db(TASK_1)) as saved,
            patch("server.services.tasks.today_in_timezone", return_value=TODAY),
            patch("server.services.tasks.utc_now", return_value=NOW_DT),
            patch("server.db.new_id", return_value="entry-1"),
        ):
            res = self.post("/api/done", {
                "taskId": "task-1",
            })

        self.assert_ok(res)

        self.assertEqual(saved["tasks"][0]["doneAt"], NOW_DT)
        self.assertEqual(saved["daysheet"][0]["type"], DaysheetEntryType.DONE)

    def test_done_task_rejects_already_done_task(self):
        with saved_db(make_db(TASK_DONE)):
            res = self.post("/api/done", {
                "taskId": "task-2",
            })

        self.assert_error(res, "already done")

    def test_undo_task(self):
        with saved_db(make_db(TASK_DONE)) as saved:
            res = self.post("/api/undo", {
                "taskId": "task-2",
            })

        self.assert_ok(res)
        self.assertIsNone(saved["tasks"][0]["doneAt"])

    def test_skip_task(self):
        task = task_record(id="task-1", name="Task A", list_id="list-1", due="2026-04-20", recur_interval_days=7)

        with (
            saved_db(make_db(task)) as saved,
            patch("server.services.tasks.today_in_timezone", return_value=TODAY),
            patch("server.db.new_id", return_value="task-2"),
        ):
            res = self.post("/api/skip-task", {
                "taskId": "task-1",
            })

        self.assert_ok(res)
        self.assertEqual(len(saved["tasks"]), 1)
        self.assertEqual(saved["tasks"][0]["id"], "task-2")
        self.assertEqual(saved["tasks"][0]["due"], "2026-04-27")

    def test_skip_task_rejects_non_recurring_task(self):
        with saved_db(make_db(TASK_1)):
            res = self.post("/api/skip-task", {
                "taskId": "task-1",
            })

        self.assert_error(res, "not recurring")

    def test_task_description_updates_description(self):
        with saved_db(make_db(TASK_1)) as saved:
            res = self.post("/api/task-description", {
                "taskId": "task-1",
                "description": "My notes",
            })

        self.assert_ok(res)
        self.assertEqual(saved["tasks"][0]["description"], "My notes")

    def test_task_description_rejects_missing_task(self):
        with saved_db(make_db()):
            res = self.post("/api/task-description", {
                "taskId": "ghost-id",
                "description": "Notes",
            })

        self.assert_error(res, "not found")

    def test_flag_task(self):
        with saved_db(make_db(TASK_1)) as saved:
            res = self.post("/api/flag-task", {
                "taskId": "task-1",
                "flagged": True,
            })

        self.assert_ok(res)
        self.assertTrue(saved["tasks"][0]["flagged"])

    def test_unflag_task(self):
        task = task_record(id="task-1", name="Task A", list_id="list-1", flagged=True)

        with saved_db(make_db(task)) as saved:
            res = self.post("/api/flag-task", {
                "taskId": "task-1",
                "flagged": False,
            })

        self.assert_ok(res)
        self.assertFalse(saved["tasks"][0]["flagged"])

    def test_flag_task_rejects_missing_task(self):
        with saved_db(make_db()):
            res = self.post("/api/flag-task", {
                "taskId": "ghost-id",
                "flagged": True,
            })

        self.assert_error(res, "not found")

    def test_get_state_normalizes_description(self):
        task_without_desc = {
            "id": "task-1",
            "name": "Task A",
            "listId": "list-1",
            "due": None,
            "doneAt": None,
        }

        with saved_db(make_db(task_without_desc)):
            res = self.client.get("/api/state")

        self.assertEqual(res.status_code, 200)
        task = res.get_json()["tasks"][0]
        self.assertEqual(task["description"], "")

    def test_get_state_normalizes_flagged(self):
        task_without_flag = {
            "id": "task-1",
            "name": "Task A",
            "listId": "list-1",
            "due": None,
            "doneAt": None,
        }

        with saved_db(make_db(task_without_flag)):
            res = self.client.get("/api/state")

        self.assertEqual(res.status_code, 200)
        task = res.get_json()["tasks"][0]
        self.assertFalse(task["flagged"])

    def test_get_state_normalizes_recur_interval(self):
        task_without_recur = {
            "id": "task-1",
            "name": "Task A",
            "listId": "list-1",
            "due": None,
            "doneAt": None,
        }

        with saved_db(make_db(task_without_recur)):
            res = self.client.get("/api/state")

        self.assertEqual(res.status_code, 200)
        task = res.get_json()["tasks"][0]
        self.assertIsNone(task["recurIntervalDays"])
        self.assertIsNone(task["recurWeekdays"])

    # ─────────────────────────── List Routes ───────────────────────────

    def test_add_list(self):
        with (
            saved_db(make_db()) as saved,
            patch("server.db.new_id", return_value="list-new"),
        ):
            res = self.post("/api/add-list", {"list": "List C"})

        self.assert_ok(res)

        names = [lst["name"] for lst in saved["lists"]]
        self.assertIn("List C", names)

    def test_add_list_rejects_duplicate(self):
        with saved_db(make_db()):
            res = self.post("/api/add-list", {"list": "List A"})

        self.assert_error(res, "already exists")

    def test_list_and_group_names_are_limited_to_15_characters(self):
        too_long = "x" * 16
        just_fits = "x" * 15

        with saved_db(make_db()):
            self.assert_error(self.post("/api/add-list", {"list": too_long}), "at most 15")
            self.assert_error(self.post("/api/add-group", {"group": too_long}), "at most 15")
            self.assert_error(
                self.post("/api/rename-list", {"list": "List A", "newName": too_long}), "at most 15"
            )
            self.assert_error(
                self.post("/api/rename-group", {"group": "Group", "newName": too_long}), "at most 15"
            )

        with saved_db(make_db()) as saved:
            self.assert_ok(self.post("/api/add-list", {"list": just_fits}))
        self.assertIn(just_fits, [lst["name"] for lst in saved["lists"]])

    def test_task_names_are_limited_to_50_characters(self):
        too_long = "x" * 51

        with saved_db(make_db()):
            self.assert_error(
                self.post("/api/add", {"list": "List A", "name": too_long}), "at most 50"
            )

    def test_add_series_checks_the_numbered_names_against_the_limit(self):
        # 48 characters plus " 10" is 51: the typed name fits but the last numbered one doesn't.
        with saved_db(make_db()):
            res = self.post("/api/add-series", {
                "list": "List A",
                "name": "x" * 48,
                "startDue": "2026-05-04",
                "intervalDays": 7,
                "count": 10,
            })

        self.assert_error(res, "at most 50")

    def test_rename_list(self):
        with saved_db(make_db()) as saved:
            res = self.post("/api/rename-list", {
                "list": "List A",
                "newName": "Renamed list",
            })

        self.assert_ok(res)

        names = [lst["name"] for lst in saved["lists"]]
        self.assertIn("Renamed list", names)
        self.assertNotIn("List A", names)

    def test_rename_list_rejects_empty_name(self):
        with saved_db(make_db()):
            res = self.post("/api/rename-list", {
                "list": "List A",
                "newName": "",
            })

        self.assert_error(res, "name is required")

    def test_delete_list(self):
        entry = daysheet_entry(id="entry-1", list_id="list-1")

        with saved_db(make_db(TASK_1, daysheet=[entry])) as saved:
            res = self.post("/api/delete-list", {"list": "List A"})

        self.assert_ok(res)

        list_names = [lst["name"] for lst in saved["lists"]]
        task_list_ids = [task["listId"] for task in saved["tasks"]]

        self.assertNotIn("List A", list_names)
        self.assertNotIn("list-1", task_list_ids)
        self.assertEqual([e["id"] for e in saved["daysheet"]], ["entry-1"])

    def test_delete_list_preserves_empty_group(self):
        grouped_list = {**LIST_1, "groupId": "group-1"}

        data = make_db(
            groups=[GROUP_1],
            lists=[grouped_list],
        )

        with saved_db(data) as saved:
            res = self.post("/api/delete-list", {"list": "List A"})

        self.assert_ok(res)
        self.assertEqual(saved["groups"], [GROUP_1])

    def test_move_list_to_group(self):
        data = make_db(groups=[GROUP_1])

        with saved_db(data) as saved:
            res = self.post("/api/move-list", {
                "list": "List B",
                "group": "Group",
            })

        self.assert_ok(res)

        lst = next(lst for lst in saved["lists"] if lst["name"] == "List B")
        self.assertEqual(lst["groupId"], "group-1")

    def test_move_list_ungroups_list(self):
        grouped_list = {**LIST_1, "groupId": "group-1"}
        data = make_db(groups=[GROUP_1], lists=[grouped_list, LIST_2])

        with saved_db(data) as saved:
            res = self.post("/api/move-list", {
                "list": "List A",
                "group": "",
            })

        self.assert_ok(res)

        lst = next(lst for lst in saved["lists"] if lst["name"] == "List A")
        self.assertIsNone(lst["groupId"])
        self.assertEqual(saved["groups"], [GROUP_1])

    def test_pin_list(self):
        with saved_db(make_db()) as saved:
            res = self.post("/api/pin-list", {"listId": "list-1", "pinned": True})

        self.assert_ok(res)
        lst = next(l for l in saved["lists"] if l["id"] == "list-1")
        self.assertTrue(lst["pinned"])

    def test_unpin_list(self):
        pinned_list = {**LIST_1, "pinned": True}
        data = make_db(lists=[pinned_list, LIST_2])

        with saved_db(data) as saved:
            res = self.post("/api/pin-list", {"listId": "list-1", "pinned": False})

        self.assert_ok(res)
        lst = next(l for l in saved["lists"] if l["id"] == "list-1")
        self.assertFalse(lst["pinned"])

    def test_pin_list_rejects_unknown_id(self):
        with saved_db(make_db()):
            res = self.post("/api/pin-list", {"listId": "no-such-id", "pinned": True})

        self.assertEqual(res.status_code, 404)

    def test_pin_list_rejects_missing_list_id(self):
        with saved_db(make_db()):
            res = self.post("/api/pin-list", {"pinned": True})

        self.assertEqual(res.status_code, 400)

    def test_pin_list_rejects_non_boolean_pinned(self):
        with saved_db(make_db()):
            res = self.post("/api/pin-list", {"listId": "list-1", "pinned": "yes"})

        self.assertEqual(res.status_code, 400)

    # ─────────────────────────── Group Routes ───────────────────────────

    def test_add_group(self):
        with (
            saved_db(make_db()) as saved,
            patch("server.db.new_id", return_value="group-new"),
        ):
            res = self.post("/api/add-group", {"group": "New Group"})

        self.assert_ok(res)

        groups = {group["name"]: group["id"] for group in saved["groups"]}
        self.assertEqual(groups["New Group"], "group-new")

    def test_add_group_rejects_duplicate(self):
        with saved_db(make_db(groups=[GROUP_1])):
            res = self.post("/api/add-group", {"group": "Group"})

        self.assert_error(res, "already exists")

    def test_rename_group(self):
        with saved_db(make_db(groups=[GROUP_1])) as saved:
            res = self.post("/api/rename-group", {
                "group": "Group",
                "newName": "Renamed group",
            })

        self.assert_ok(res)

        names = [group["name"] for group in saved["groups"]]
        self.assertIn("Renamed group", names)
        self.assertNotIn("Group", names)

    def test_rename_group_rejects_missing_group(self):
        with saved_db(make_db(groups=[GROUP_1])):
            res = self.post("/api/rename-group", {
                "group": "Missing group",
                "newName": "New group",
            })

        self.assert_error(res, "not found")

    def test_delete_group_ungroups_lists(self):
        grouped_list = {**LIST_1, "groupId": "group-1"}
        data = make_db(groups=[GROUP_1], lists=[grouped_list, LIST_2])

        with saved_db(data) as saved:
            res = self.post("/api/delete-group", {"group": "Group"})

        self.assert_ok(res)
        self.assertEqual(saved["groups"], [])

        lst = next(lst for lst in saved["lists"] if lst["id"] == "list-1")
        self.assertIsNone(lst["groupId"])

    # ─────────────────────────── Daysheet Routes ───────────────────────────

    def test_add_log_entry(self):
        with (
            saved_db(make_db(TASK_1)) as saved,
            patch("server.services.daysheet.today_in_timezone", return_value=TODAY),
            patch("server.services.daysheet.utc_now", return_value=NOW_DT),
            patch("server.db.new_id", return_value="entry-1"),
        ):
            res = self.post("/api/log", {
                "list": "List A",
                "text": "Talked with team",
                "date": TODAY,
            })

        self.assert_ok(res)

        entry = saved["daysheet"][0]
        self.assertEqual(entry["type"], DaysheetEntryType.LOG)
        self.assertEqual(entry["text"], "Talked with team")
        self.assertEqual(entry["datetime"], NOW_DT)

    def test_add_log_entry_uses_start_of_selected_future_date(self):
        with (
            saved_db(make_db(TASK_1)) as saved,
            patch("server.services.daysheet.today_in_timezone", return_value=TODAY),
            patch("server.db.new_id", return_value="entry-1"),
        ):
            res = self.post("/api/log", {
                "list": "List A",
                "text": "Planned ahead",
                "date": "2026-04-30",
            })

        self.assert_ok(res)
        self.assertEqual(saved["daysheet"][0]["datetime"], "2026-04-30T00:00:00Z")

    def test_continue_task(self):
        with (
            saved_db(make_db(TASK_1)) as saved,
            patch("server.services.daysheet.today_in_timezone", return_value=TODAY),
            patch("server.db.new_id", return_value="entry-1"),
        ):
            res = self.post("/api/continue", {
                "taskId": "task-1",
            })

        self.assert_ok(res)

        entry = saved["daysheet"][0]
        self.assertEqual(entry["type"], DaysheetEntryType.CONTINUE)
        self.assertEqual(entry["text"], "Task A")

    def test_continue_task_rejects_missing_task(self):
        with saved_db(make_db(TASK_1)):
            res = self.post("/api/continue", {
                "taskId": "ghost-id",
            })

        self.assert_error(res, "not found")

    def test_edit_daysheet_log_entry(self):
        entry = daysheet_entry(id="entry-1", text="Old text")

        with saved_db(make_db(TASK_1, daysheet=[entry])) as saved:
            res = self.post("/api/daysheet/edit", {
                "id": "entry-1",
                "text": "New text",
            })

        self.assert_ok(res)
        self.assertEqual(saved["daysheet"][0]["text"], "New text")

    def test_edit_daysheet_rejects_text_over_50_characters(self):
        entry = daysheet_entry(id="entry-1", text="Old text")

        with saved_db(make_db(TASK_1, daysheet=[entry])):
            res = self.post("/api/daysheet/edit", {"id": "entry-1", "text": "z" * 51})

        self.assert_error(res, "at most 50")

    def test_edit_daysheet_rejects_non_log_entry(self):
        entry = daysheet_entry(
            id="entry-1",
            type=DaysheetEntryType.DONE,
            text="Task A",
        )

        with saved_db(make_db(TASK_1, daysheet=[entry])):
            res = self.post("/api/daysheet/edit", {
                "id": "entry-1",
                "text": "New text",
            })

        self.assert_error(res, "only log entries")

    def test_delete_daysheet_entry(self):
        entry = daysheet_entry(id="entry-1")

        with saved_db(make_db(TASK_1, daysheet=[entry])) as saved:
            res = self.post("/api/daysheet/delete", {"id": "entry-1"})

        self.assert_ok(res)
        self.assertEqual(saved["daysheet"], [])

    def test_delete_daysheet_entry_rejects_missing_entry(self):
        with saved_db(make_db(TASK_1)):
            res = self.post("/api/daysheet/delete", {"id": "missing-entry"})

        self.assert_error(res, "entry not found")


class SpaFallbackTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        dist = Path(self.tmp.name)
        (dist / "index.html").write_text("<html>app</html>")
        assets = dist / "assets"
        assets.mkdir()
        (assets / "main.js").write_text("console.log('hi')")

        with patch("server.api.DIST_DIR", dist):
            self.app = create_app(TEST_CONFIG)
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmp.cleanup()

    def test_root_serves_index_html(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"app", res.data)

    def test_spa_route_falls_back_to_index_html(self):
        res = self.client.get("/tasks")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"app", res.data)

    def test_nested_spa_route_falls_back_to_index_html(self):
        res = self.client.get("/list/some-uuid")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"app", res.data)

    def test_existing_asset_is_served_directly(self):
        res = self.client.get("/assets/main.js")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"console.log", res.data)

    def test_api_routes_not_shadowed_by_spa(self):
        res = self.client.get("/api/auth/status")
        self.assertEqual(res.status_code, 200)
        self.assertIn("authenticated", res.get_json())


if __name__ == "__main__":
    unittest.main()
