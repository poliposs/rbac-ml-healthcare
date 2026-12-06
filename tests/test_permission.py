from app.permissions import ROLE_PERMISSIONS, has_permission


def test_doctor_can_view_and_export():
    assert has_permission("doctor", "view_patient")
    assert has_permission("doctor", "export_patient")


def test_nurse_can_view_but_not_export_or_edit_diagnosis():
    assert has_permission("nurse", "view_patient")
    assert not has_permission("nurse", "export_patient")
    assert not has_permission("nurse", "edit_patient")


def test_admin_cannot_read_clinical_data():
    # Separation of duties: admin manages and audits but never reads records.
    assert not has_permission("admin", "view_patient")
    assert not has_permission("admin", "export_patient")


def test_only_admin_can_view_audit_logs_and_manage_users():
    assert has_permission("admin", "view_audit_logs")
    assert has_permission("admin", "manage_users")
    assert not has_permission("doctor", "view_audit_logs")
    assert not has_permission("nurse", "manage_users")


def test_unknown_role_is_denied():
    assert not has_permission("hacker", "view_patient")


def test_unknown_permission_is_denied():
    assert not has_permission("doctor", "launch_missiles")


def test_matrix_roles_match_database_roles():
    # Must match the CHECK constraint in schema.sql, or a role could exist in
    # one place and not the other.
    assert set(ROLE_PERMISSIONS) == {"doctor", "nurse", "admin"}