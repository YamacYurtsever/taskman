import functools
import json
import os
import secrets
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

from cachelib.file import FileSystemCache
from flask import Flask, Response, jsonify, redirect, request, send_from_directory, session
from flask_session import Session

from server import config, db, mcp_routes
from server.constants import DATE_FORMAT, SESSIONS_PATH, DaysheetEntryType

DIST_DIR = Path(__file__).resolve().parent.parent / "client" / "dist"
from server.services import auth
from server.services.breakdown import (
    NotConfigured,
    RateLimited,
    generate_breakdown,
    is_enabled as ai_enabled,
)
from server.services.daysheet import add_log, continue_task
from server.services.export import build_export
from server.services.tasks import (
    add_task,
    add_task_series,
    delete_task,
    duplicate_task,
    done_task,
    edit_task,
    flag_task,
    move_task,
    set_task_description,
    skip_task,
    undo_task,
)
from server.services.utils import (
    MAX_CONTAINER_NAME_LENGTH,
    MAX_LOG_TEXT_LENGTH,
    ServiceError,
    delete_list,
    find_group,
    find_list,
    local_date_from_storage,
    local_time_from_storage,
    normalize_task,
    require_hex_color,
    require_name,
    require_timezone,
    today_in_timezone,
    utc_now,
)


# ─────────────────────────── Response Helpers ───────────────────────────

def ok(message=""):
    return jsonify({"ok": True, "message": message})


def fail(message, status=400):
    return jsonify({"ok": False, "message": message}), status


def respond(result):
    ok_, message = result
    return jsonify({"ok": ok_, "message": message}), 200 if ok_ else 400


# ─────────────────────────── App Factory ───────────────────────────

def create_app(test_config=None):
    app = Flask(__name__)

    if test_config is None:
        is_production = bool(os.environ.get("TASKMAN_BASE_URL"))

        if is_production:
            missing = [v for v in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET") if not os.environ.get(v)]
            if missing:
                raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")
        else:
            os.environ.setdefault("OAUTHLIB_INSECURE_TRANSPORT", "1")

        cfg = config.load()
        if not cfg.get("secretKey"):
            cfg["secretKey"] = secrets.token_hex(32)
            config.save(cfg)
        SESSIONS_PATH.mkdir(parents=True, exist_ok=True)
        app.config.update({
            "SECRET_KEY": cfg["secretKey"],
            "SESSION_TYPE": "cachelib",
            "SESSION_CACHELIB": FileSystemCache(str(SESSIONS_PATH)),
            "SESSION_COOKIE_HTTPONLY": True,
            "SESSION_COOKIE_SAMESITE": "Lax",
            "SESSION_COOKIE_SECURE": is_production,
        })
    else:
        app.config.update(test_config)

    Session(app)
    app.register_blueprint(mcp_routes.bp)

    # ─────────────────────────── Auth ───────────────────────────

    def require_auth(f):
        @functools.wraps(f)
        def wrapper(*args, **kwargs):
            if not auth.is_authenticated(session):
                return fail("not authenticated", 401)
            return f(*args, **kwargs)
        return wrapper


    def user_config_and_timezone(email: str):
        cfg = config.load(email)
        tz_name = require_timezone(cfg.get("calendarTimezone") or "UTC")
        return cfg, tz_name


    @app.get("/api/auth/status")
    def auth_status():
        return jsonify({"authenticated": auth.is_authenticated(session)})


    @app.get("/api/oauth/start")
    def oauth_start():
        try:
            result = auth.begin_oauth(request.headers.get("Origin"))
            session["oauth_state"] = result["state"]
            session["code_verifier"] = result["code_verifier"]
            session["frontend_url"] = result["frontend_url"]
            return jsonify({"url": result["url"]})
        except ServiceError as e:
            return fail(str(e), 500)


    @app.get("/api/oauth/callback")
    def oauth_callback():
        try:
            result = auth.complete_oauth(
                request.url,
                session.get("oauth_state"),
                request.args.get("state"),
                session.get("code_verifier"),
            )
            session.pop("code_verifier", None)

            if auth.is_authenticated(session) and session["email"] != result["email"]:
                session.pop("oauth_state", None)
                session.pop("frontend_url", None)
                return fail(
                    f"signed in as {session['email']}, but reconnected with "
                    f"{result['email']} — please reconnect using the same Google account",
                    400,
                )

            auth.persist_user_auth(result["email"], result["refresh_token"])
            session["authenticated"] = True
            session["email"] = result["email"]
            frontend_url = session.pop("frontend_url", auth.default_frontend_url())
            session.pop("oauth_state", None)
            return redirect(frontend_url)

        except ServiceError as e:
            return fail(str(e), 400)


    @app.post("/api/logout")
    def logout():
        session.clear()
        return ok()

    # ─────────────────────────── Config / State ───────────────────────────

    @app.get("/api/config")
    @require_auth
    def get_config():
        email = session["email"]
        cfg, tz_name = user_config_and_timezone(email)

        try:
            user_calendars = auth.fetch_user_calendars(cfg.get("googleRefreshToken"))
            calendar_auth_valid = True
        except auth.CalendarAuthError:
            user_calendars = []
            calendar_auth_valid = False

        calendar_url = auth.build_calendar_url(
            cfg.get("calendars") or [],
            tz_name,
            user_calendars,
        )

        return jsonify({
            "calendarUrl": calendar_url,
            "calendarTimezone": tz_name,
            "userCalendars": user_calendars,
            "accentColor": cfg.get("accentColor"),
            "pastColor": cfg.get("pastColor"),
            "todayColor": cfg.get("todayColor"),
            "calendarAuthValid": calendar_auth_valid,
            "aiEnabled": ai_enabled(),
        })

    @app.get("/api/next-event")
    @require_auth
    def get_next_event():
        email = session["email"]
        cfg, tz_name = user_config_and_timezone(email)
        refresh_token = cfg.get("googleRefreshToken")

        try:
            user_calendars = auth.fetch_user_calendars(refresh_token)
        except auth.CalendarAuthError:
            return jsonify({"event": None})

        calendar_ids = auth.effective_calendar_ids(cfg.get("calendars") or [], user_calendars)

        try:
            event = auth.fetch_next_event(refresh_token, calendar_ids, tz_name)
        except auth.CalendarAuthError:
            event = None

        return jsonify({"event": event})

    @app.post("/api/config/timezone")
    @require_auth
    def set_timezone():
        email = session["email"]
        body = request.get_json(force=True) or {}

        try:
            tz_name = require_timezone(require_name(body.get("timezone"), "timezone"))
            cfg = config.load(email)
            cfg["calendarTimezone"] = tz_name
            config.save(cfg, email)

            return ok()
        except ServiceError as e:
            return fail(str(e))

    @app.post("/api/config/accent-color")
    @require_auth
    def set_accent_color():
        email = session["email"]
        body = request.get_json(force=True) or {}

        try:
            raw = body.get("accentColor")
            color = require_hex_color(raw) if raw is not None else None
            cfg = config.load(email)
            cfg["accentColor"] = color
            config.save(cfg, email)

            return ok()
        except ServiceError as e:
            return fail(str(e))

    # Due-date colors: "future" is the accent color (above), so only past and today live here.
    DUE_COLOR_KEYS = {"past": "pastColor", "today": "todayColor"}

    @app.post("/api/config/due-color")
    @require_auth
    def set_due_color():
        email = session["email"]
        body = request.get_json(force=True) or {}

        try:
            key = DUE_COLOR_KEYS.get(body.get("which"))
            if not key:
                raise ServiceError("which must be 'past' or 'today'")
            raw = body.get("color")
            color = require_hex_color(raw) if raw is not None else None
            cfg = config.load(email)
            cfg[key] = color
            config.save(cfg, email)

            return ok()
        except ServiceError as e:
            return fail(str(e))

    @app.get("/api/state")
    @require_auth
    def get_state():
        email = session["email"]
        _, tz_name = user_config_and_timezone(email)
        data = db.load(email)
        return jsonify({
            "groups": data["groups"],
            "lists": data["lists"],
            "tasks": [normalize_task(t) for t in data["tasks"]],
            "today": today_in_timezone(tz_name),
        })

    @app.get("/api/export")
    @require_auth
    def export_data():
        email = session["email"]
        _, tz_name = user_config_and_timezone(email)
        payload = build_export(db.load(email), utc_now())
        filename = f"taskman-{today_in_timezone(tz_name)}.json"
        return Response(
            json.dumps(payload, indent=2, ensure_ascii=False),
            mimetype="application/json",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    # ─────────────────────────── Daysheet Reads ───────────────────────────

    @app.get("/api/daysheet")
    @require_auth
    def get_daysheet():
        email = session["email"]
        _, tz_name = user_config_and_timezone(email)
        target = request.args.get("date") or today_in_timezone(tz_name)

        try:
            datetime.strptime(target, DATE_FORMAT)
        except ValueError:
            return jsonify({"error": f"invalid date '{target}'"}), 400

        data = db.load(email)
        lists = {lst["id"]: lst for lst in data["lists"]}
        groups = {grp["id"]: grp for grp in data["groups"]}

        entries = sorted(
            (e for e in data["daysheet"] if local_date_from_storage(e["datetime"], tz_name) == target),
            key=lambda e: e["datetime"],
        )

        enriched = []
        sections_with_entries = set()
        for entry in entries:
            lst = lists.get(entry["listId"])
            group_id = lst["groupId"] if lst else None
            section_id = f"group:{group_id}" if group_id else f"list:{entry['listId']}"
            sections_with_entries.add(section_id)

            enriched.append({
                **entry,
                "localTime": local_time_from_storage(entry["datetime"], tz_name),
                "listName": lst["name"] if lst else "Deleted list",
                "sectionId": section_id,
                "sectionName": groups[group_id]["name"] if group_id else (lst["name"] if lst else "Deleted list"),
                "inGroup": bool(group_id),
            })

        pinned_sections = []
        for lst in data["lists"]:
            if not lst.get("pinned"):
                continue
            group_id = lst.get("groupId")
            section_id = f"group:{group_id}" if group_id else f"list:{lst['id']}"
            if section_id in sections_with_entries:
                continue
            pinned_sections.append({
                "sectionId": section_id,
                "sectionName": groups[group_id]["name"] if group_id and group_id in groups else lst["name"],
                "inGroup": bool(group_id),
            })

        return jsonify({"date": target, "entries": enriched, "pinnedSections": pinned_sections})

    # ─────────────────────────── Task Routes ───────────────────────────

    @app.post("/api/add")
    @require_auth
    def api_add():
        email = session["email"]
        _, tz_name = user_config_and_timezone(email)
        body = request.get_json(force=True) or {}
        return respond(add_task(
            body.get("list", ""),
            body.get("name", ""),
            body.get("due"),
            body.get("recurIntervalDays"),
            body.get("recurWeekdays"),
            email=email,
            tz_name=tz_name,
        ))

    @app.post("/api/add-series")
    @require_auth
    def api_add_series():
        email = session["email"]
        _, tz_name = user_config_and_timezone(email)
        body = request.get_json(force=True) or {}
        return respond(add_task_series(
            body.get("list", ""),
            body.get("name", ""),
            body.get("startDue", ""),
            body.get("intervalDays"),
            body.get("count"),
            body.get("weekdays"),
            email=email,
            tz_name=tz_name,
        ))

    @app.post("/api/edit")
    @require_auth
    def api_edit():
        email = session["email"]
        _, tz_name = user_config_and_timezone(email)
        body = request.get_json(force=True) or {}
        return respond(edit_task(
            body.get("taskId", ""),
            body.get("newName"),
            body.get("due"),
            "due" in body,
            body.get("recurIntervalDays"),
            "recurIntervalDays" in body or "recurWeekdays" in body,
            body.get("recurWeekdays"),
            email=email,
            tz_name=tz_name,
        ))

    @app.post("/api/delete")
    @require_auth
    def api_delete():
        email = session["email"]
        _, tz_name = user_config_and_timezone(email)
        body = request.get_json(force=True) or {}
        return respond(delete_task(
            body.get("taskId", ""),
            email=email,
            tz_name=tz_name,
        ))

    @app.post("/api/duplicate")
    @require_auth
    def api_duplicate():
        email = session["email"]
        _, tz_name = user_config_and_timezone(email)
        body = request.get_json(force=True) or {}
        return respond(duplicate_task(
            body.get("taskId", ""),
            email=email,
            tz_name=tz_name,
        ))

    @app.post("/api/move-task")
    @require_auth
    def api_move_task():
        email = session["email"]
        _, tz_name = user_config_and_timezone(email)
        body = request.get_json(force=True) or {}
        return respond(move_task(
            body.get("taskId", ""),
            body.get("newList", ""),
            email=email,
            tz_name=tz_name,
        ))

    @app.post("/api/done")
    @require_auth
    def api_done():
        email = session["email"]
        _, tz_name = user_config_and_timezone(email)
        body = request.get_json(force=True) or {}
        return respond(done_task(
            body.get("taskId", ""),
            email=email,
            tz_name=tz_name,
        ))

    @app.post("/api/skip-task")
    @require_auth
    def api_skip_task():
        email = session["email"]
        _, tz_name = user_config_and_timezone(email)
        body = request.get_json(force=True) or {}
        return respond(skip_task(
            body.get("taskId", ""),
            email=email,
            tz_name=tz_name,
        ))

    @app.post("/api/undo")
    @require_auth
    def api_undo():
        email = session["email"]
        _, tz_name = user_config_and_timezone(email)
        body = request.get_json(force=True) or {}
        return respond(undo_task(
            body.get("taskId", ""),
            email=email,
            tz_name=tz_name,
        ))

    @app.post("/api/task-description")
    @require_auth
    def api_task_description():
        email = session["email"]
        _, tz_name = user_config_and_timezone(email)
        body = request.get_json(force=True) or {}
        return respond(set_task_description(
            body.get("taskId", ""),
            body.get("description", ""),
            email=email,
            tz_name=tz_name,
        ))

    @app.post("/api/task-breakdown")
    @require_auth
    def api_task_breakdown():
        email = session["email"]
        body = request.get_json(force=True) or {}

        try:
            result = generate_breakdown(body.get("taskId", ""), email)
        except ServiceError as e:
            return fail(str(e), 429 if isinstance(e, RateLimited) else 503 if isinstance(e, NotConfigured) else 400)

        return jsonify({"ok": True, "message": "" if result["changed"] else "nothing to organize", **result})

    @app.post("/api/flag-task")
    @require_auth
    def api_flag_task():
        email = session["email"]
        _, tz_name = user_config_and_timezone(email)
        body = request.get_json(force=True) or {}
        return respond(flag_task(
            body.get("taskId", ""),
            body.get("flagged", False),
            email=email,
            tz_name=tz_name,
        ))

    # ─────────────────────────── List Routes ───────────────────────────

    @app.post("/api/add-list")
    @require_auth
    def api_add_list():
        email = session["email"]
        body = request.get_json(force=True) or {}

        try:
            list_name = require_name(body.get("list"), max_len=MAX_CONTAINER_NAME_LENGTH)

            data = db.load(email)
            if find_list(data, list_name):
                raise ServiceError(f"list '{list_name}' already exists")

            data["lists"].append({
                "id": db.new_id(),
                "name": list_name,
                "groupId": None,
                "pinned": False,
            })

            db.save(data, email)
            return ok()
        except ServiceError as e:
            return fail(str(e))

    @app.post("/api/rename-list")
    @require_auth
    def api_rename_list():
        email = session["email"]
        body = request.get_json(force=True) or {}

        try:
            list_name = body.get("list", "")
            new_name = require_name(body.get("newName"), max_len=MAX_CONTAINER_NAME_LENGTH)

            data = db.load(email)

            lst = find_list(data, list_name)
            if not lst:
                raise ServiceError(f"list '{list_name}' not found")

            existing = find_list(data, new_name)
            if existing and existing["id"] != lst["id"]:
                raise ServiceError(f"list '{new_name}' already exists")

            lst["name"] = new_name
            db.save(data, email)
            return ok()
        except ServiceError as e:
            return fail(str(e))

    @app.post("/api/delete-list")
    @require_auth
    def api_delete_list():
        email = session["email"]
        body = request.get_json(force=True) or {}

        try:
            list_name = body.get("list", "")

            data = db.load(email)
            lst = find_list(data, list_name)
            if not lst:
                raise ServiceError(f"list '{list_name}' not found")

            delete_list(data, lst)

            db.save(data, email)
            return ok()
        except ServiceError as e:
            return fail(str(e))

    @app.post("/api/move-list")
    @require_auth
    def api_move_list():
        email = session["email"]
        body = request.get_json(force=True) or {}

        try:
            list_name = body.get("list", "")
            group_name = body.get("group", None)

            data = db.load(email)

            lst = find_list(data, list_name)
            if not lst:
                raise ServiceError(f"list '{list_name}' not found")

            if group_name == "":
                lst["groupId"] = None
            else:
                group = find_group(data, group_name)
                if not group:
                    raise ServiceError(f"group '{group_name}' not found")
                lst["groupId"] = group["id"]

            db.save(data, email)
            return ok()
        except ServiceError as e:
            return fail(str(e))

    @app.post("/api/pin-list")
    @require_auth
    def api_pin_list():
        email = session["email"]
        body = request.get_json(force=True) or {}

        list_id = body.get("listId", "")
        pinned = body.get("pinned")

        if not list_id:
            return fail("listId is required")
        if not isinstance(pinned, bool):
            return fail("pinned must be a boolean")

        data = db.load(email)
        lst = next((l for l in data["lists"] if l["id"] == list_id), None)
        if not lst:
            return fail(f"list '{list_id}' not found", 404)

        lst["pinned"] = pinned
        db.save(data, email)
        return ok()

    # ─────────────────────────── Group Routes ───────────────────────────

    @app.post("/api/add-group")
    @require_auth
    def api_add_group():
        email = session["email"]
        body = request.get_json(force=True) or {}

        try:
            group_name = require_name(body.get("group"), max_len=MAX_CONTAINER_NAME_LENGTH)

            data = db.load(email)
            if find_group(data, group_name):
                raise ServiceError(f"group '{group_name}' already exists")

            data["groups"].append({
                "id": db.new_id(),
                "name": group_name,
            })

            db.save(data, email)
            return ok()
        except ServiceError as e:
            return fail(str(e))

    @app.post("/api/rename-group")
    @require_auth
    def api_rename_group():
        email = session["email"]
        body = request.get_json(force=True) or {}

        try:
            group_name = body.get("group", "")
            new_name = require_name(body.get("newName"), max_len=MAX_CONTAINER_NAME_LENGTH)

            data = db.load(email)

            group = find_group(data, group_name)
            if not group:
                raise ServiceError(f"group '{group_name}' not found")

            existing = find_group(data, new_name)
            if existing and existing["id"] != group["id"]:
                raise ServiceError(f"group '{new_name}' already exists")

            group["name"] = new_name
            db.save(data, email)
            return ok()
        except ServiceError as e:
            return fail(str(e))

    @app.post("/api/delete-group")
    @require_auth
    def api_delete_group():
        email = session["email"]
        body = request.get_json(force=True) or {}

        try:
            group_name = body.get("group", "")

            data = db.load(email)

            group = find_group(data, group_name)
            if not group:
                raise ServiceError(f"group '{group_name}' not found")

            for lst in data["lists"]:
                if lst["groupId"] == group["id"]:
                    lst["groupId"] = None

            data["groups"] = [g for g in data["groups"] if g["id"] != group["id"]]

            db.save(data, email)
            return ok()
        except ServiceError as e:
            return fail(str(e))

    # ─────────────────────────── Daysheet Routes ───────────────────────────

    @app.post("/api/log")
    @require_auth
    def api_log():
        email = session["email"]
        _, tz_name = user_config_and_timezone(email)
        body = request.get_json(force=True) or {}
        return respond(add_log(
            body.get("list", ""),
            body.get("text", ""),
            body.get("date"),
            email=email,
            tz_name=tz_name,
        ))

    @app.post("/api/continue")
    @require_auth
    def api_continue():
        email = session["email"]
        _, tz_name = user_config_and_timezone(email)
        body = request.get_json(force=True) or {}
        return respond(continue_task(
            body.get("taskId", ""),
            email=email,
            tz_name=tz_name,
        ))

    @app.post("/api/daysheet/edit")
    @require_auth
    def api_daysheet_edit():
        email = session["email"]
        body = request.get_json(force=True) or {}

        try:
            entry_id = body.get("id", "")
            new_text = require_name(body.get("text"), "text", max_len=MAX_LOG_TEXT_LENGTH)

            data = db.load(email)

            entry = next((e for e in data["daysheet"] if e["id"] == entry_id), None)
            if not entry:
                raise ServiceError("entry not found")

            if entry["type"] != DaysheetEntryType.LOG:
                raise ServiceError("only log entries can be edited")

            entry["text"] = new_text

            db.save(data, email)
            return ok()
        except ServiceError as e:
            return fail(str(e))

    @app.post("/api/daysheet/delete")
    @require_auth
    def api_daysheet_delete():
        email = session["email"]
        body = request.get_json(force=True) or {}
        entry_id = body.get("id", "")

        data = db.load(email)

        before = len(data["daysheet"])
        data["daysheet"] = [e for e in data["daysheet"] if e["id"] != entry_id]

        if len(data["daysheet"]) == before:
            return fail("entry not found")

        db.save(data, email)
        return ok()

    # ─────────────────────────── SPA Fallback ───────────────────────────

    dist_dir = DIST_DIR
    if dist_dir.exists():
        @app.get("/", defaults={"path": ""})
        @app.get("/<path:path>")
        def spa(path):
            candidate = dist_dir / path
            if path and candidate.is_file():
                return send_from_directory(dist_dir, path)
            return send_from_directory(dist_dir, "index.html")

    return app
