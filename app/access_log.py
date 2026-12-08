"""Access logging: writes one row to access_logs per meaningful action.

This table is the foundation for detection (and later ML), so each row is
self-contained: role and department are copied in at the time of the action.

Design decisions:
- Denied attempts are logged too (success = 0). An attacker probing pages
  they should not reach is exactly the behaviour detection must see.
- Logging happens on the server, inside the same request, so it cannot be
  skipped by the client.
- Unknown usernames are NOT written here, because access_logs.user_id must
  point at a real user. They are recorded in login_attempts instead.
"""
from flask import g, request, session

from .db import get_db
from .util import utc_now

# Maps each permission to one of the action types the access_logs table allows.
PERMISSION_ACTIONS = {
    "view_patient": "view",
    "create_patient": "edit",
    "edit_patient": "edit",
    "edit_vitals_notes": "edit",
    "export_patient": "export",
    "view_audit_logs": "view_audit",
    "view_alerts": "view_audit",
    "resolve_alerts": "manage_user",
    "manage_users": "manage_user",
}


def action_for(permission):
    return PERMISSION_ACTIONS.get(permission, "view")


def log_access(action, success=True, patient_id=None, failure_reason=None, user=None):
    user = user if user is not None else g.get("user")
    if user is None:
        return  # nobody identified: nothing valid to attach the row to

    db = get_db()
    patient_department_id = None
    if patient_id is not None:
        row = db.execute(
            "SELECT department_id FROM patients WHERE id = ?", (patient_id,)
        ).fetchone()
        if row is None:
            patient_id = None  # unknown patient id: keep the foreign key valid
        else:
            patient_department_id = row["department_id"]

    db.execute(
        "INSERT INTO access_logs"
        " (timestamp, user_id, role, user_department_id, patient_id,"
        "  patient_department_id, action, session_id, success, failure_reason,"
        "  ip_address)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            utc_now(), user["id"], user["role"], user["department_id"],
            patient_id, patient_department_id, action,
            session.get("sid", "no-session"),
            1 if success else 0, failure_reason, request.remote_addr,
        ),
    )
    db.commit()