import uuid
from pathlib import Path
from typing import Any

from app.mcp_server._helpers import fetch_user_rows, resolve_user_id
from simulator.db import get_crm_conn


def get_feedback_requests(user_id_or_email: str, db_path: Path | None = None) -> dict[str, Any]:
    """Retrieve submitted feature requests, integration asks, UX/accessibility feedback, and product feedback."""
    res = fetch_user_rows("feedback_requests", user_id_or_email, db_path=db_path)
    if not res["found"]:
        return res
    return {"found": True, "user_id": res["user_id"], "feedback": res["records"]}


def submit_feedback_request(
    user_id_or_email: str,
    feedback_type: str,
    title: str,
    description: str,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Submit a new feature request, improvement, integration ask, UI/UX, accessibility, or performance feedback."""
    uid = resolve_user_id(user_id_or_email, db_path)
    if not uid:
        return {"submitted": False, "error": f"No user found matching '{user_id_or_email}'."}
    fb_id = f"fb_{uuid.uuid4().hex[:6]}"
    with get_crm_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO feedback_requests (id, user_id, feedback_type, title, description, status, votes)
            VALUES (?, ?, ?, ?, ?, 'submitted', 1)
            """,
            (fb_id, uid, feedback_type.strip().lower(), title.strip(), description.strip()),
        )
    return {"submitted": True, "feedback_id": fb_id, "feedback_type": feedback_type, "title": title}
