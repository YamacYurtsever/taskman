import os
from enum import Enum
from pathlib import Path


# ─────────────────────────── Paths ───────────────────────────

FRONTEND_URL = "http://127.0.0.1:5173"
DEV_API_BASE = "http://127.0.0.1:5050"

_taskman_dir_env = os.environ.get("TASKMAN_DIR")
TASKMAN_DIR = Path(_taskman_dir_env) if _taskman_dir_env else Path.home() / ".taskman"
USERS_PATH = TASKMAN_DIR / "users"
CONFIG_PATH = TASKMAN_DIR / "config.json"
DB_PATH = TASKMAN_DIR / "db.json"
SESSIONS_PATH = TASKMAN_DIR / "sessions"
MCP_OAUTH_PATH = TASKMAN_DIR / "mcp_oauth.json"


# ─────────────────────────── Defaults ───────────────────────────

EMPTY_DB = {
    "groups": [],
    "lists": [],
    "tasks": [],
    "daysheet": [],
}


# ─────────────────────────── Date / Time ───────────────────────────

DATE_FORMAT = "%Y-%m-%d"
DATE_INPUT_FORMATS = (DATE_FORMAT, "%d/%m/%Y", "%d-%m-%Y")
DATETIME_FORMAT = "%Y-%m-%dT%H:%M:%S"


# ─────────────────────────── Domain ───────────────────────────

class DaysheetEntryType(str, Enum):
    LOG = "log"
    CONTINUE = "continue"
    DONE = "done"


# ─────────────────────────── Misc ───────────────────────────

COMPLETION_SOUND = "/System/Library/Sounds/Glass.aiff"

CALENDAR_PRESET_COLORS = ["#33B679", "#E67C73", "#B39DDB"]
