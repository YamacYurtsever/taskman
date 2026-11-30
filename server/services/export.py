from server.services.utils import normalize_task

# Bump when the shape of the export changes, so a future import can tell the versions apart.
EXPORT_VERSION = 1


def build_export(data: dict, exported_at: str) -> dict:
    """Everything a user owns, as one JSON-ready dict.

    Only the user's own data goes in (groups, lists, tasks, the daysheet). Credentials, the
    Google refresh token, sessions, connected-agent tokens and settings live elsewhere and
    are never part of this.
    """
    return {
        "app": "taskman",
        "version": EXPORT_VERSION,
        "exportedAt": exported_at,
        "groups": data["groups"],
        "lists": data["lists"],
        "tasks": [normalize_task(task) for task in data["tasks"]],
        "daysheet": data["daysheet"],
    }
