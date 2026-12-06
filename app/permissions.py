"""The permission matrix: the single source of truth for who may do what.

Design decisions:
- Permissions live in code (not the database): easy to review, version-controlled
  and testable, and there is no admin screen to attack.
- Deny by default: a role or permission not listed here is refused.
- Separation of duties: the admin manages users and audits behaviour but has
  NO clinical permissions, so one compromised admin account cannot both read
  patient data and control the audit trail.
"""

ROLE_PERMISSIONS = {
    "doctor": {
        "view_patient",
        "create_patient",
        "edit_patient",
        "edit_vitals_notes",
        "export_patient",
    },
    "nurse": {
        "view_patient",
        "edit_vitals_notes",
    },
    "admin": {
        "view_audit_logs",
        "view_alerts",
        "resolve_alerts",
        "manage_users",
    },
}


def has_permission(role, permission):
    """True only if this role is in the matrix AND holds this permission."""
    return permission in ROLE_PERMISSIONS.get(role, set())