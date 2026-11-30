"""MCP tool registry and JSON-RPC dispatch.

Each tool declares the OAuth scope it needs (`read` / `write` / `delete`) and
calls the same service functions the REST API uses. Scopes are enforced here,
on every call, independent of what `tools/list` advertises.
"""
import json

from server import config, db
from server.services import daysheet, tasks
from server.services.utils import (
    ServiceError,
    delete_group,
    delete_list,
    find_group,
    find_list,
    local_date_from_storage,
    local_time_from_storage,
    parse_date,
    require_name,
    require_task_by_id,
    require_timezone,
    today_in_timezone,
)

SUPPORTED_PROTOCOLS = ("2025-06-18", "2025-03-26", "2024-11-05")
SERVER_INFO = {"name": "taskman", "version": "1.0.0"}

INVALID_REQUEST, METHOD_NOT_FOUND, INVALID_PARAMS = -32600, -32601, -32602


class Ctx:
    def __init__(self, email: str):
        self.email = email
        cfg = config.load(email)
        self.tz = require_timezone(cfg.get("calendarTimezone") or "UTC")


# ─────────────────────────── Helpers ───────────────────────────

def _ensure(result) -> str:
    ok, message = result
    if not ok:
        raise ServiceError(message)
    return "done"


def _task_view(data: dict, task: dict) -> dict:
    lst = next((l for l in data["lists"] if l["id"] == task["listId"]), None)
    group = next((g for g in data["groups"] if lst and g["id"] == lst.get("groupId")), None)
    return {
        "id": task["id"],
        "name": task["name"],
        "list": lst["name"] if lst else None,
        "group": group["name"] if group else None,
        "due": task.get("due"),
        "done": bool(task.get("doneAt")),
        "doneAt": task.get("doneAt"),
        "flagged": task.get("flagged", False),
        "recurIntervalDays": task.get("recurIntervalDays"),
        "recurWeekdays": task.get("recurWeekdays"),
        "description": task.get("description", ""),
    }


def _date_arg(value) -> str | None:
    return parse_date(value) if value else None


# ─────────────────────────── Read tools ───────────────────────────

def t_list_lists(ctx: Ctx, args: dict):
    data = db.load(ctx.email)
    groups = {g["id"]: g["name"] for g in data["groups"]}
    pending = {}
    for t in data["tasks"]:
        if not t.get("doneAt"):
            pending[t["listId"]] = pending.get(t["listId"], 0) + 1
    return {
        "groups": [g["name"] for g in data["groups"]],
        "lists": [
            {
                "name": l["name"],
                "group": groups.get(l.get("groupId")),
                "pinned": l.get("pinned", False),
                "pendingTasks": pending.get(l["id"], 0),
            }
            for l in data["lists"]
        ],
        "today": today_in_timezone(ctx.tz),
    }


def t_list_tasks(ctx: Ctx, args: dict):
    data = db.load(ctx.email)
    status = args.get("status", "pending")
    if status not in ("pending", "done", "all"):
        raise ServiceError("status must be pending, done, or all")
    due_by = _date_arg(args.get("dueOnOrBefore"))

    views = []
    for t in data["tasks"]:
        v = _task_view(data, t)
        if status == "pending" and v["done"]:
            continue
        if status == "done" and not v["done"]:
            continue
        if args.get("list") and v["list"] != args["list"]:
            continue
        if args.get("group") and v["group"] != args["group"]:
            continue
        if args.get("flagged") is not None and v["flagged"] != bool(args["flagged"]):
            continue
        if due_by and not (v["due"] and v["due"] <= due_by):
            continue
        views.append(v)
    return {"tasks": views}


def t_get_task(ctx: Ctx, args: dict):
    data = db.load(ctx.email)
    return _task_view(data, require_task_by_id(data, args.get("taskId", "")))


def t_get_daysheet(ctx: Ctx, args: dict):
    target = _date_arg(args.get("date")) or today_in_timezone(ctx.tz)
    data = db.load(ctx.email)
    lists = {l["id"]: l["name"] for l in data["lists"]}
    entries = sorted(
        (e for e in data["daysheet"] if local_date_from_storage(e["datetime"], ctx.tz) == target),
        key=lambda e: e["datetime"],
    )
    return {
        "date": target,
        "entries": [
            {
                "id": e["id"],
                "time": local_time_from_storage(e["datetime"], ctx.tz),
                "list": lists.get(e["listId"], "Deleted list"),
                "type": e["type"],
                "text": e["text"],
            }
            for e in entries
        ],
    }


# ─────────────────────────── Write tools ───────────────────────────

def t_add_task(ctx: Ctx, args: dict):
    return _ensure(tasks.add_task(
        args.get("list", ""), args.get("name", ""), args.get("due"),
        args.get("recurIntervalDays"), args.get("recurWeekdays"), email=ctx.email, tz_name=ctx.tz,
    ))


def t_edit_task(ctx: Ctx, args: dict):
    data = db.load(ctx.email)
    current = require_task_by_id(data, args.get("taskId", ""))
    return _ensure(tasks.edit_task(
        current["id"],
        args.get("name") or current["name"],
        args.get("due"), "due" in args,
        args.get("recurIntervalDays"), "recurIntervalDays" in args or "recurWeekdays" in args,
        args.get("recurWeekdays"),
        email=ctx.email, tz_name=ctx.tz,
    ))


def t_complete_task(ctx: Ctx, args: dict):
    return _ensure(tasks.done_task(args.get("taskId", ""), email=ctx.email, tz_name=ctx.tz))


def t_skip_task(ctx: Ctx, args: dict):
    return _ensure(tasks.skip_task(args.get("taskId", ""), email=ctx.email, tz_name=ctx.tz))


def t_flag_task(ctx: Ctx, args: dict):
    if not isinstance(args.get("flagged"), bool):
        raise ServiceError("flagged must be a boolean")
    return _ensure(tasks.flag_task(args.get("taskId", ""), args["flagged"], email=ctx.email, tz_name=ctx.tz))


def t_set_description(ctx: Ctx, args: dict):
    description = args.get("description")
    if not isinstance(description, str):
        raise ServiceError("description must be a string")
    return _ensure(tasks.set_task_description(args.get("taskId", ""), description, email=ctx.email, tz_name=ctx.tz))


def t_log_entry(ctx: Ctx, args: dict):
    return _ensure(daysheet.add_log(
        args.get("list", ""), args.get("text", ""), args.get("date"), email=ctx.email, tz_name=ctx.tz,
    ))


def t_continue_task(ctx: Ctx, args: dict):
    return _ensure(daysheet.continue_task(args.get("taskId", ""), email=ctx.email, tz_name=ctx.tz))


# ─────────────────────────── Delete tools ───────────────────────────

def t_delete_task(ctx: Ctx, args: dict):
    return _ensure(tasks.delete_task(args.get("taskId", ""), email=ctx.email, tz_name=ctx.tz))


def t_delete_list(ctx: Ctx, args: dict):
    name = require_name(args.get("list"), "list")
    data = db.load(ctx.email)
    lst = find_list(data, name)
    if not lst:
        raise ServiceError(f"list '{name}' not found")
    delete_list(data, lst)
    db.save(data, ctx.email)
    return "done"


def t_delete_group(ctx: Ctx, args: dict):
    name = require_name(args.get("group"), "group")
    data = db.load(ctx.email)
    group = find_group(data, name)
    if not group:
        raise ServiceError(f"group '{name}' not found")
    delete_group(data, group)
    db.save(data, ctx.email)
    return "done"


def t_delete_daysheet_entry(ctx: Ctx, args: dict):
    entry_id = args.get("id", "")
    data = db.load(ctx.email)
    before = len(data["daysheet"])
    data["daysheet"] = [e for e in data["daysheet"] if e["id"] != entry_id]
    if len(data["daysheet"]) == before:
        raise ServiceError("entry not found")
    db.save(data, ctx.email)
    return "done"


# ─────────────────────────── Registry ───────────────────────────

def _schema(properties: dict, required: list[str] | None = None) -> dict:
    return {"type": "object", "properties": properties, "required": required or []}


_STR = {"type": "string"}
_TASK_ID = {"type": "string", "description": "Task id, as returned by list_tasks"}
_DATE = {"type": "string", "description": "Date as YYYY-MM-DD"}
_WEEKDAYS = {
    "type": "array",
    "items": {"type": "integer", "minimum": 0, "maximum": 6},
    "minItems": 1,
    "description": "Make the task recur weekly on these days, 0 (Monday) to 6 (Sunday)",
}

TOOLS: dict[str, dict] = {}


def _tool(name: str, scope: str, description: str, schema: dict, handler):
    TOOLS[name] = {"scope": scope, "description": description, "inputSchema": schema, "handler": handler}


_tool("list_lists", "read", "List all groups and lists (with pending task counts) and today's date.",
      _schema({}), t_list_lists)
_tool("list_tasks", "read", "List tasks. Defaults to pending tasks across all lists.", _schema({
    "list": {**_STR, "description": "Only tasks in this list name"},
    "group": {**_STR, "description": "Only tasks in lists of this group name"},
    "status": {"type": "string", "enum": ["pending", "done", "all"]},
    "flagged": {"type": "boolean"},
    "dueOnOrBefore": {**_DATE, "description": "Only tasks due on or before this date"},
}), t_list_tasks)
_tool("get_task", "read", "Get one task, including its full description.",
      _schema({"taskId": _TASK_ID}, ["taskId"]), t_get_task)
_tool("get_daysheet", "read", "Get the daysheet entries for a date (defaults to today).",
      _schema({"date": _DATE}), t_get_daysheet)

_tool("add_task", "write", "Add a task to an existing list.", _schema({
    "list": {**_STR, "description": "Existing list name"},
    "name": _STR,
    "due": _DATE,
    "recurIntervalDays": {"type": "integer", "minimum": 1, "description": "Make the task recur every N days"},
    "recurWeekdays": _WEEKDAYS,
}, ["list", "name"]), t_add_task)
_tool("edit_task", "write",
      "Rename a task and/or change its due date or recurrence. Recurrence is replaced as a whole: "
      "give recurIntervalDays or recurWeekdays (not both); pass null for due or both recurrence fields to clear.",
      _schema({
          "taskId": _TASK_ID, "name": _STR,
          "due": {"type": ["string", "null"], "description": "YYYY-MM-DD or null"},
          "recurIntervalDays": {"type": ["integer", "null"], "minimum": 1},
          "recurWeekdays": {**_WEEKDAYS, "type": ["array", "null"]},
      }, ["taskId"]), t_edit_task)
_tool("complete_task", "write", "Mark a task done (logs to the daysheet; recurring tasks roll forward).",
      _schema({"taskId": _TASK_ID}, ["taskId"]), t_complete_task)
_tool("skip_task", "write", "Skip the current occurrence of a recurring task.",
      _schema({"taskId": _TASK_ID}, ["taskId"]), t_skip_task)
_tool("flag_task", "write", "Flag or unflag a task as planned for today.",
      _schema({"taskId": _TASK_ID, "flagged": {"type": "boolean"}}, ["taskId", "flagged"]), t_flag_task)
_tool("set_task_description", "write", "Replace a task's description (markdown-style text, `- [ ]` checklists).",
      _schema({"taskId": _TASK_ID, "description": _STR}, ["taskId", "description"]), t_set_description)
_tool("log_entry", "write", "Add a daysheet log entry to a list (defaults to today).",
      _schema({"list": _STR, "text": _STR, "date": _DATE}, ["list", "text"]), t_log_entry)
_tool("continue_task", "write", "Record in the daysheet that you worked on a task today without finishing it.",
      _schema({"taskId": _TASK_ID}, ["taskId"]), t_continue_task)

_tool("delete_task", "delete", "Permanently delete a task.",
      _schema({"taskId": _TASK_ID}, ["taskId"]), t_delete_task)
_tool("delete_list", "delete", "Permanently delete a list and all of its tasks.",
      _schema({"list": _STR}, ["list"]), t_delete_list)
_tool("delete_group", "delete", "Delete a group; its lists are kept and become ungrouped.",
      _schema({"group": _STR}, ["group"]), t_delete_group)
_tool("delete_daysheet_entry", "delete", "Permanently delete a daysheet entry by id (see get_daysheet).",
      _schema({"id": _STR}, ["id"]), t_delete_daysheet_entry)


# ─────────────────────────── JSON-RPC dispatch ───────────────────────────

def rpc_error(req_id, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def _tool_result(text: str, is_error: bool = False) -> dict:
    return {"content": [{"type": "text", "text": text}], "isError": is_error}


def call_tool(name: str, args: dict, email: str, scopes: list[str]) -> dict:
    tool = TOOLS.get(name)
    if not tool:
        raise KeyError(name)
    if tool["scope"] not in scopes:
        return _tool_result(f"permission denied: '{name}' requires the '{tool['scope']}' scope", True)

    try:
        result = tool["handler"](Ctx(email), args)
    except ServiceError as e:
        return _tool_result(str(e), True)

    return _tool_result(result if isinstance(result, str) else json.dumps(result, indent=2))


def handle_message(msg, email: str, scopes: list[str]) -> dict | None:
    """Handle one JSON-RPC message. Returns None for notifications."""
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or "method" not in msg:
        return rpc_error(msg.get("id") if isinstance(msg, dict) else None, INVALID_REQUEST, "invalid request")

    req_id, method = msg.get("id"), msg["method"]
    params = msg.get("params") or {}
    is_notification = "id" not in msg

    if is_notification:
        return None

    if method == "initialize":
        asked = params.get("protocolVersion")
        version = asked if asked in SUPPORTED_PROTOCOLS else SUPPORTED_PROTOCOLS[0]
        return {"jsonrpc": "2.0", "id": req_id, "result": {
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": SERVER_INFO,
        }}

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        listed = [
            {"name": n, "description": t["description"], "inputSchema": t["inputSchema"]}
            for n, t in TOOLS.items() if t["scope"] in scopes
        ]
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": listed}}

    if method == "tools/call":
        name, args = params.get("name"), params.get("arguments") or {}
        if not isinstance(args, dict):
            return rpc_error(req_id, INVALID_PARAMS, "arguments must be an object")
        try:
            return {"jsonrpc": "2.0", "id": req_id, "result": call_tool(name, args, email, scopes)}
        except KeyError:
            return rpc_error(req_id, INVALID_PARAMS, f"unknown tool '{name}'")

    return rpc_error(req_id, METHOD_NOT_FOUND, f"method '{method}' not found")
