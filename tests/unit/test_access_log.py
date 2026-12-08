import pytest

from app import create_app
from app.db import get_db, init_db
from app.seed import seed_patients

DOCTOR = ("dr_murphy", "Demo-Doctor-1!")
NURSE = ("nurse_kelly", "Demo-Nurse-1!")
ADMIN = ("admin_walsh", "Demo-Admin-1!")


@pytest.fixture
def app(tmp_path):
    app = create_app({
        "SECRET_KEY": "test-only",
        "DATABASE_PATH": str(tmp_path / "test.db"),
        "WTF_CSRF_ENABLED": False,
    })
    with app.app_context():
        init_db()
        seed_patients()
    return app


@pytest.fixture
def client(app):
    return app.test_client()


def login(client, creds):
    client.post("/login", data={"username": creds[0], "password": creds[1]})


def log_rows(app, where="1=1"):
    with app.app_context():
        return get_db().execute(
            f"SELECT * FROM access_logs WHERE {where} ORDER BY id"
        ).fetchall()


def test_viewing_a_patient_writes_a_complete_log_row(app, client):
    login(client, DOCTOR)
    assert client.get("/patients/1").status_code == 200
    row = log_rows(app, "action = 'view'")[-1]
    assert row["patient_id"] == 1
    assert row["role"] == "doctor"
    assert row["success"] == 1
    assert row["user_department_id"] == row["patient_department_id"]  # Cardiology
    assert len(row["session_id"]) == 32
    assert row["timestamp"].endswith("+00:00")  # ISO 8601, UTC


def test_patient_page_shows_the_record(client):
    login(client, DOCTOR)
    assert b"Aoife Brennan" in client.get("/patients/1").data


def test_denied_access_is_logged_with_a_reason(app, client):
    login(client, NURSE)
    assert client.get("/patients/export").status_code == 403
    row = log_rows(app, "action = 'export'")[-1]
    assert row["success"] == 0
    assert row["failure_reason"] == "permission_denied"
    assert row["role"] == "nurse"


def test_denied_view_records_which_patient_was_targeted(app, client):
    login(client, ADMIN)
    assert client.get("/patients/3").status_code == 403
    row = log_rows(app, "action = 'view'")[-1]
    assert row["patient_id"] == 3
    assert row["success"] == 0


def test_missing_patient_is_logged_as_not_found(app, client):
    login(client, DOCTOR)
    assert client.get("/patients/9999").status_code == 404
    row = log_rows(app, "action = 'view'")[-1]
    assert row["success"] == 0
    assert row["failure_reason"] == "not_found"
    assert row["patient_id"] is None


def test_login_and_logout_share_one_session_id(app, client):
    login(client, DOCTOR)
    client.post("/logout")
    rows = log_rows(app)
    assert [r["action"] for r in rows] == ["login", "logout"]
    assert rows[0]["session_id"] == rows[1]["session_id"]


def test_failed_login_for_a_known_user_is_logged(app, client):
    client.post("/login", data={"username": DOCTOR[0], "password": "wrong"})
    row = log_rows(app)[-1]
    assert row["action"] == "login"
    assert row["success"] == 0
    assert row["failure_reason"] == "bad_password"


def test_unknown_username_goes_to_login_attempts_only(app, client):
    client.post("/login", data={"username": "ghost", "password": "x"})
    assert log_rows(app) == []
    with app.app_context():
        count = get_db().execute("SELECT COUNT(*) FROM login_attempts").fetchone()[0]
    assert count == 1


def test_audit_page_shows_other_users_activity(app, client):
    login(client, DOCTOR)
    client.get("/patients/2")
    admin = app.test_client()
    login(admin, ADMIN)
    page = admin.get("/admin/audit").data
    assert b"dr_murphy" in page
    assert b"view" in page
    assert log_rows(app, "action = 'view_audit'")  # viewing the audit is logged too


def test_seed_patients_is_repeatable(app):
    with app.app_context():
        seed_patients()  # second run must not duplicate anything
        db = get_db()
        assert db.execute("SELECT COUNT(*) FROM patients").fetchone()[0] == 12
        assert db.execute("SELECT COUNT(*) FROM patient_assignments").fetchone()[0] == 10