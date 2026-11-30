import re

from server import db
from server.constants import DaysheetEntryType
from server.services.utils import (
    ServiceError,
    add_daysheet_entry,
    add_days_to_date,
    next_weekday_date,
    parse_date,
    remove_daysheet_entries,
    require_list,
    MAX_TASK_NAME_LENGTH,
    require_name,
    require_task_by_id,
    reset_checkboxes,
    service,
    today_in_timezone,
    utc_now,
)

MAX_SERIES_COUNT = 100
_TRAILING_NUMBER_RE = re.compile(r"(\d+)$")


def _copied_task_name(data, list_id: str, task_name: str) -> str:
    existing = {t["name"] for t in data["tasks"] if t["listId"] == list_id}

    base_name = f"{task_name} Copied"
    if base_name not in existing:
        return base_name

    copy_index = 2
    while f"{base_name} {copy_index}" in existing:
        copy_index += 1

    return f"{base_name} {copy_index}"


def _series_names(base_name: str, count: int) -> list[str]:
    match = _TRAILING_NUMBER_RE.search(base_name)
    if match:
        prefix = base_name[:match.start()]
        width = len(match.group(1))
        start = int(match.group(1))
        return [f"{prefix}{str(start + i).zfill(width)}" for i in range(count)]

    return [base_name] + [f"{base_name} {i}" for i in range(2, count + 1)]


def _weekdays(value) -> list[int] | None:
    """Validate a weekday list: 0 (Monday) to 6 (Sunday), unique, sorted. None means unset."""
    if value is None:
        return None
    if (
        not isinstance(value, list)
        or not value
        or any(type(day) is not int or not 0 <= day <= 6 for day in value)
    ):
        raise ServiceError("recurWeekdays must be a list of days from 0 (Monday) to 6 (Sunday)")
    return sorted(set(value))


def _recurrence(interval, weekdays) -> tuple[int | None, list[int] | None]:
    """Validate a task's recurrence: every N days or on chosen weekdays, never both."""
    interval = _positive_int(interval, "recurIntervalDays") if interval is not None else None
    weekdays = _weekdays(weekdays)
    if interval is not None and weekdays is not None:
        raise ServiceError("a task recurs by days between or by weekdays, not both")
    return interval, weekdays


def _is_recurring(task: dict) -> bool:
    return bool(task.get("recurIntervalDays") or task.get("recurWeekdays"))


def _weekday_dates(start: str, weekdays: list[int], count: int) -> list[str]:
    """count dates on the given weekdays, the first being start itself when it matches."""
    dates = [next_weekday_date(start, weekdays, include_start=True)]
    while len(dates) < count:
        dates.append(next_weekday_date(dates[-1], weekdays))
    return dates


def _positive_int(value, field: str) -> int:
    try:
        value = int(value)
    except (TypeError, ValueError):
        raise ServiceError(f"{field} must be a positive integer")

    if value <= 0:
        raise ServiceError(f"{field} must be a positive integer")

    return value


# ─────────────────────────── Create / Edit ───────────────────────────

@service
def add_task(
    list_name: str,
    task_name: str,
    due: str | None = None,
    recur_interval_days: int | None = None,
    recur_weekdays: list[int] | None = None,
    email: str | None = None,
    tz_name: str = "UTC",
):
    task_name = require_name(task_name, max_len=MAX_TASK_NAME_LENGTH)
    recur_interval_days, recur_weekdays = _recurrence(recur_interval_days, recur_weekdays)

    # A weekday task without a due date starts on the next chosen day (today counts).
    if due:
        first_due = parse_date(due)
    elif recur_weekdays:
        first_due = next_weekday_date(today_in_timezone(tz_name), recur_weekdays, include_start=True)
    else:
        first_due = None

    data = db.load(email)
    lst = require_list(data, list_name)

    data["tasks"].append({
        "id": db.new_id(),
        "name": task_name,
        "listId": lst["id"],
        "due": first_due,
        "doneAt": None,
        "description": "",
        "flagged": False,
        "recurIntervalDays": recur_interval_days,
        "recurWeekdays": recur_weekdays,
    })

    db.save(data, email)


@service
def add_task_series(
    list_name: str,
    base_name: str,
    start_due: str,
    interval_days: int | None,
    count: int,
    weekdays: list[int] | None = None,
    email: str | None = None,
    tz_name: str = "UTC",
):
    base_name = require_name(base_name)
    weekdays = _weekdays(weekdays)
    if weekdays is None:
        start = parse_date(start_due)
        interval_days = _positive_int(interval_days, "intervalDays")
    else:
        # On chosen weekdays instead of every N days; the start defaults to today.
        start = parse_date(start_due) if start_due else today_in_timezone(tz_name)
    count = _positive_int(count, "count")

    if count > MAX_SERIES_COUNT:
        raise ServiceError(f"count must be at most {MAX_SERIES_COUNT}")

    data = db.load(email)
    lst = require_list(data, list_name)

    names = _series_names(base_name, count)
    # The numbered names are longer than the typed one, so check the finished names.
    if any(len(name) > MAX_TASK_NAME_LENGTH for name in names):
        raise ServiceError(f"name must be at most {MAX_TASK_NAME_LENGTH} characters")
    dues = (
        _weekday_dates(start, weekdays, count)
        if weekdays is not None
        else [add_days_to_date(start, i * interval_days) for i in range(count)]
    )
    data["tasks"].extend(
        {
            "id": db.new_id(),
            "name": name,
            "listId": lst["id"],
            "due": dues[i],
            "doneAt": None,
            "description": "",
            "flagged": False,
        }
        for i, name in enumerate(names)
    )

    db.save(data, email)


@service
def edit_task(
    task_id: str,
    new_name: str,
    due: str | None = None,
    update_due: bool = False,
    recur_interval_days: int | None = None,
    update_recur: bool = False,
    recur_weekdays: list[int] | None = None,
    email: str | None = None,
    tz_name: str = "UTC",
):
    new_name = require_name(new_name, max_len=MAX_TASK_NAME_LENGTH)

    data = db.load(email)
    task = require_task_by_id(data, task_id)

    task["name"] = new_name

    if update_due:
        task["due"] = parse_date(due) if due else None

    # Recurrence is replaced as a whole: whichever of the two is not given is cleared.
    if update_recur:
        task["recurIntervalDays"], task["recurWeekdays"] = _recurrence(recur_interval_days, recur_weekdays)

    db.save(data, email)


# ─────────────────────────── Delete / Move ───────────────────────────

@service
def delete_task(task_id: str, email: str | None = None, tz_name: str = "UTC"):
    data = db.load(email)
    require_task_by_id(data, task_id)

    data["tasks"] = [t for t in data["tasks"] if t["id"] != task_id]

    db.save(data, email)


@service
def move_task(task_id: str, new_list_name: str, email: str | None = None, tz_name: str = "UTC"):
    data = db.load(email)

    task = require_task_by_id(data, task_id)
    new_lst = require_list(data, new_list_name)

    task["listId"] = new_lst["id"]

    db.save(data, email)


@service
def duplicate_task(task_id: str, email: str | None = None, tz_name: str = "UTC"):
    data = db.load(email)
    task = require_task_by_id(data, task_id)

    data["tasks"] = [*data["tasks"], {
        "id": db.new_id(),
        "name": _copied_task_name(data, task["listId"], task["name"]),
        "listId": task["listId"],
        "due": task.get("due"),
        "doneAt": None,
        "description": task.get("description", ""),
        "flagged": False,
        "recurIntervalDays": task.get("recurIntervalDays"),
        "recurWeekdays": task.get("recurWeekdays"),
    }]

    db.save(data, email)


def _replace_with_next_occurrence(data, task, today: str):
    recur_interval_days = task.get("recurIntervalDays")
    recur_weekdays = task.get("recurWeekdays")
    base_due = task.get("due") or today
    next_due = (
        next_weekday_date(base_due, recur_weekdays)
        if recur_weekdays
        else add_days_to_date(base_due, recur_interval_days)
    )

    data["tasks"] = [t for t in data["tasks"] if t["id"] != task["id"]]
    data["tasks"].append({
        "id": db.new_id(),
        "name": task["name"],
        "listId": task["listId"],
        "due": next_due,
        "doneAt": None,
        "description": reset_checkboxes(task.get("description", "")),
        "flagged": False,
        "recurIntervalDays": recur_interval_days,
        "recurWeekdays": recur_weekdays,
    })


# ─────────────────────────── Completion State ───────────────────────────

@service
def done_task(task_id: str, email: str | None = None, tz_name: str = "UTC"):
    data = db.load(email)
    task = require_task_by_id(data, task_id)

    if task["doneAt"]:
        raise ServiceError(f"task '{task['name']}' is already done")

    today = today_in_timezone(tz_name)
    completed_at = utc_now()

    remove_daysheet_entries(
        data,
        task["listId"],
        DaysheetEntryType.CONTINUE,
        tz_name,
        task["name"],
        today,
    )

    add_daysheet_entry(
        data,
        task["listId"],
        DaysheetEntryType.DONE,
        task["name"],
        completed_at,
    )

    if _is_recurring(task):
        _replace_with_next_occurrence(data, task, today)
    else:
        task["doneAt"] = completed_at
        task["flagged"] = False

    db.save(data, email)


@service
def skip_task(task_id: str, email: str | None = None, tz_name: str = "UTC"):
    data = db.load(email)
    task = require_task_by_id(data, task_id)

    if not _is_recurring(task):
        raise ServiceError(f"task '{task['name']}' is not recurring")

    today = today_in_timezone(tz_name)
    _replace_with_next_occurrence(data, task, today)

    db.save(data, email)


@service
def flag_task(task_id: str, flagged: bool, email: str | None = None, tz_name: str = "UTC"):
    data = db.load(email)
    task = require_task_by_id(data, task_id)
    task["flagged"] = flagged
    db.save(data, email)


@service
def set_task_description(task_id: str, description: str, email: str | None = None, tz_name: str = "UTC"):
    data = db.load(email)
    task = require_task_by_id(data, task_id)
    task["description"] = description
    db.save(data, email)


@service
def undo_task(task_id: str, email: str | None = None, tz_name: str = "UTC"):
    data = db.load(email)
    task = require_task_by_id(data, task_id)

    if not task["doneAt"]:
        raise ServiceError(f"task '{task['name']}' is not done")

    task["doneAt"] = None

    db.save(data, email)
