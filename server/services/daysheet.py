from server import db
from server.constants import DaysheetEntryType
from server.services.utils import (
    ServiceError,
    add_daysheet_entry,
    find_daysheet_entry,
    has_daysheet_entry,
    parse_date,
    remove_daysheet_entries,
    require_list,
    MAX_LOG_TEXT_LENGTH,
    require_name,
    require_task_by_id,
    service,
    storage_datetime_for_local_date,
    today_in_timezone,
    utc_now,
)


# ─────────────────────────── Logs ───────────────────────────

@service
def add_log(
    list_name: str,
    text: str,
    entry_day: str | None = None,
    email: str | None = None,
    tz_name: str = "UTC",
):
    text = require_name(text, "text", max_len=MAX_LOG_TEXT_LENGTH)

    data = db.load(email)
    lst = require_list(data, list_name)

    today = today_in_timezone(tz_name)
    target_day = parse_date(entry_day) if entry_day else today
    if target_day == today:
        timestamp = utc_now()
    elif target_day > today:
        timestamp = storage_datetime_for_local_date(target_day, tz_name, hour=0, minute=0)
    else:
        timestamp = storage_datetime_for_local_date(target_day, tz_name)
    add_daysheet_entry(data, lst["id"], DaysheetEntryType.LOG, text, timestamp)

    db.save(data, email)


@service
def edit_log(list_name: str, text: str, new_text: str, email: str | None = None, tz_name: str = "UTC"):
    text = require_name(text, "text")
    new_text = require_name(new_text, "new text", max_len=MAX_LOG_TEXT_LENGTH)

    data = db.load(email)
    lst = require_list(data, list_name)

    entry = find_daysheet_entry(
        data, lst["id"], DaysheetEntryType.LOG, text, today_in_timezone(tz_name), tz_name,
    )
    if not entry:
        raise ServiceError(f"log entry '{text}' not found")

    entry["text"] = new_text
    db.save(data, email)


@service
def delete_log(list_name: str, text: str, email: str | None = None, tz_name: str = "UTC"):
    text = require_name(text, "text")

    data = db.load(email)
    lst = require_list(data, list_name)

    deleted = remove_daysheet_entries(
        data,
        lst["id"],
        DaysheetEntryType.LOG,
        tz_name,
        text,
        today_in_timezone(tz_name),
    )

    if not deleted:
        raise ServiceError(f"log entry '{text}' not found")

    db.save(data, email)


# ─────────────────────────── Continue Entries ───────────────────────────

@service
def continue_task(task_id: str, email: str | None = None, tz_name: str = "UTC"):
    data = db.load(email)
    task = require_task_by_id(data, task_id)
    task_name = task["name"]

    today = today_in_timezone(tz_name)

    if has_daysheet_entry(data, task["listId"], DaysheetEntryType.DONE, task_name, today, tz_name):
        raise ServiceError(f"'{task_name}' was already finished today")

    if has_daysheet_entry(data, task["listId"], DaysheetEntryType.CONTINUE, task_name, today, tz_name):
        raise ServiceError(f"'{task_name}' was already continued today")

    add_daysheet_entry(data, task["listId"], DaysheetEntryType.CONTINUE, task_name, utc_now())

    db.save(data, email)
