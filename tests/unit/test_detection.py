from datetime import datetime, timedelta, timezone

import pytest

from app import create_app
from app.db import get_db, init_db
from app.detection import (
    HIGH_VOLUME_THRESHOLD, RULE_HIGH_VOLUME, WINDOW_MINUTES, check_high_volume_access,
)
from app.seed import seed_patients

NOW = datetime(2026, 12, 8, 12, 0, 0, tzinfo=timezone.utc)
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


def user_id(db, username):
    return db.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()["id"]


def add_view(db, uid, patient_id, seconds_ago, success=1, action="view"):
    stamp = (NOW - timedelta(seconds=seconds_ago)).isoformat(timespec="seconds")
    db.execute(
        "INSERT INTO access_logs (timestamp, user_id, role, patient_id, action,"
        " session_id, success) VALUES (?, ?, 'doctor', ?, ?, 'sess', ?)",
        (stamp, uid, patient_id, action, success),
    )
    db.commit()


def alert_count(db):
    return db.execute("SELECT COUNT(*) FROM alerts").fetchone()[0]


def test_below_threshold_raises_no_alert(app):
    with app.app_context():
        db = get_db()
        uid = user_id(db, "dr_murphy")
        for pid in range(1, HIGH_VOLUME_THRESHOLD):          # one short of the threshold
            add_view(db, uid, pid, seconds_ago=30)
        assert check_high_volume_access(db, uid, now=NOW) is None
        assert alert_count(db) == 0


def test_reaching_the_threshold_raises_an_alert(app):
    with app.app_context():
        db = get_db()
        uid = user_id(db, "dr_murphy")
        for pid in range(1, HIGH_VOLUME_THRESHOLD + 1):
            add_view(db, uid, pid, seconds_ago=30)
        alert_id = check_high_volume_access(db, uid, now=NOW)
        assert alert_id is not None
        alert = db.execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone()
        assert alert["rule"] == RULE_HIGH_VOLUME
        assert alert["user_id"] == uid
        assert alert["status"] == "open"
        assert str(HIGH_VOLUME_THRESHOLD) in alert["detail"]


def test_views_outside_the_window_do_not_count(app):
    with app.app_context():
        db = get_db()
        uid = user_id(db, "dr_murphy")
        old = (WINDOW_MINUTES + 5) * 60
        for pid in range(1, HIGH_VOLUME_THRESHOLD + 1):
            add_view(db, uid, pid, seconds_ago=old)
        assert check_high_volume_access(db, uid, now=NOW) is None


def test_repeat_views_of_one_patient_do_not_count(app):
    # Design decision: the rule looks for many DIFFERENT records, not refreshes.
    with app.app_context():
        db = get_db()
        uid = user_id(db, "dr_murphy")
        for _ in range(HIGH_VOLUME_THRESHOLD * 3):
            add_view(db, uid, 1, seconds_ago=10)
        assert check_high_volume_access(db, uid, now=NOW) is None


def test_denied_and_non_view_actions_do_not_count(app):
    with app.app_context():
        db = get_db()
        uid = user_id(db, "dr_murphy")
        for pid in range(1, HIGH_VOLUME_THRESHOLD + 1):
            add_view(db, uid, pid, seconds_ago=10, success=0)       # denied views
            add_view(db, uid, pid, seconds_ago=10, action="export")  # not a view
        assert check_high_volume_access(db, uid, now=NOW) is None


def test_no_duplicate_alert_while_one_is_open(app):
    with app.app_context():
        db = get_db()
        uid = user_id(db, "dr_murphy")
        for pid in range(1, HIGH_VOLUME_THRESHOLD + 1):
            add_view(db, uid, pid, seconds_ago=30)
        assert check_high_volume_access(db, uid, now=NOW) is not None
        assert check_high_volume_access(db, uid, now=NOW) is None
        assert alert_count(db) == 1


def test_other_users_views_are_not_added_together(app):
    with app.app_context():
        db = get_db()
        doctor, nurse = user_id(db, "dr_murphy"), user_id(db, "nurse_kelly")
        for pid in range(1, 6):
            add_view(db, doctor, pid, seconds_ago=30)
            add_view(db, nurse, pid + 5, seconds_ago=30)
        assert check_high_volume_access(db, doctor, now=NOW) is None
        assert check_high_volume_access(db, nurse, now=NOW) is None


def login(client, creds):
    client.post("/login", data={"username": creds[0], "password": creds[1]})


def test_end_to_end_mass_access_appears_on_the_admin_alert_page(app):
    doctor = app.test_client()
    login(doctor, DOCTOR)
    for pid in range(1, HIGH_VOLUME_THRESHOLD + 1):
        assert doctor.get(f"/patients/{pid}").status_code == 200

    admin = app.test_client()
    login(admin, ADMIN)
    page = admin.get("/admin/alerts").data
    assert RULE_HIGH_VOLUME.encode() in page
    assert b"dr_murphy" in page


def test_end_to_end_normal_use_raises_no_alert(app):
    nurse = app.test_client()
    login(nurse, NURSE)
    for pid in range(1, HIGH_VOLUME_THRESHOLD):               # 7 records: normal
        nurse.get(f"/patients/{pid}")

    admin = app.test_client()
    login(admin, ADMIN)
    page = admin.get("/admin/alerts").data
    assert RULE_HIGH_VOLUME.encode() not in page
    assert b"No alerts" in page