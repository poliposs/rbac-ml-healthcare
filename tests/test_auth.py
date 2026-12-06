import pytest

from app import create_app
from app.db import get_db, init_db
from app.seed import seed_users

DOCTOR = ("dr_murphy", "Demo-Doctor-1!")


def make_app(tmp_path, csrf_enabled):
    app = create_app({
        "SECRET_KEY": "test-only",
        "DATABASE_PATH": str(tmp_path / "test.db"),
        "WTF_CSRF_ENABLED": csrf_enabled,
    })
    with app.app_context():
        init_db()
        seed_users()
    return app


@pytest.fixture
def app(tmp_path):
    # CSRF is switched off here so tests can post forms directly;
    # one separate test below proves it is enforced when switched on.
    return make_app(tmp_path, csrf_enabled=False)


@pytest.fixture
def client(app):
    return app.test_client()


def login(client, username, password):
    return client.post("/login", data={"username": username, "password": password})


def test_home_redirects_to_login_when_logged_out(client):
    response = client.get("/")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_correct_login_reaches_home(client):
    response = login(client, *DOCTOR)
    assert response.status_code == 302
    assert client.get("/").status_code == 200


def test_wrong_password_is_rejected(client):
    response = login(client, DOCTOR[0], "wrong-password")
    assert b"Invalid username or password" in response.data
    assert client.get("/").status_code == 302


def test_unknown_user_gets_the_same_message(client):
    response = login(client, "ghost", "whatever")
    assert b"Invalid username or password" in response.data


def test_passwords_are_stored_hashed(app):
    with app.app_context():
        row = get_db().execute(
            "SELECT password_hash FROM users WHERE username = ?", (DOCTOR[0],)
        ).fetchone()
    assert row["password_hash"].startswith("$argon2")
    assert DOCTOR[1] not in row["password_hash"]


def test_every_login_attempt_is_recorded(app, client):
    login(client, DOCTOR[0], "wrong-password")
    login(client, *DOCTOR)
    login(client, "ghost", "whatever")
    with app.app_context():
        rows = get_db().execute(
            "SELECT user_id, success FROM login_attempts ORDER BY id"
        ).fetchall()
    assert [r["success"] for r in rows] == [0, 1, 0]
    assert rows[2]["user_id"] is None  # unknown username has no user id


def test_logout_ends_the_session(client):
    login(client, *DOCTOR)
    client.post("/logout")
    assert client.get("/").status_code == 302


def test_deactivated_user_cannot_log_in(app, client):
    with app.app_context():
        db = get_db()
        db.execute("UPDATE users SET is_active = 0 WHERE username = ?", (DOCTOR[0],))
        db.commit()
    response = login(client, *DOCTOR)
    assert b"Invalid username or password" in response.data


def test_login_without_csrf_token_is_rejected(tmp_path):
    app = make_app(tmp_path, csrf_enabled=True)
    response = app.test_client().post(
        "/login", data={"username": DOCTOR[0], "password": DOCTOR[1]}
    )
    assert response.status_code == 400