import pytest

from app import create_app
from app.db import get_db, init_db
from app.seed import seed_users

USERS = {
    "doctor": ("dr_murphy", "Demo-Doctor-1!"),
    "nurse": ("nurse_kelly", "Demo-Nurse-1!"),
    "admin": ("admin_walsh", "Demo-Admin-1!"),
}


@pytest.fixture
def app(tmp_path):
    app = create_app({
        "SECRET_KEY": "test-only",
        "DATABASE_PATH": str(tmp_path / "test.db"),
        "WTF_CSRF_ENABLED": False,
    })
    with app.app_context():
        init_db()
        seed_users()
    return app


@pytest.fixture
def client(app):
    return app.test_client()


def login_as(client, role):
    username, password = USERS[role]
    client.post("/login", data={"username": username, "password": password})


# (role, url, expected status). This table IS the permission matrix, tested
# through the real web routes rather than the function alone.
ACCESS_MATRIX = [
    ("doctor", "/patients", 200),
    ("doctor", "/patients/export", 200),
    ("doctor", "/admin/audit", 403),
    ("doctor", "/admin/alerts", 403),
    ("nurse", "/patients", 200),
    ("nurse", "/patients/export", 403),
    ("nurse", "/admin/audit", 403),
    ("nurse", "/admin/alerts", 403),
    ("admin", "/patients", 403),
    ("admin", "/patients/export", 403),
    ("admin", "/admin/audit", 200),
    ("admin", "/admin/alerts", 200),
]


@pytest.mark.parametrize("role, url, expected", ACCESS_MATRIX)
def test_role_access_matrix(client, role, url, expected):
    login_as(client, role)
    assert client.get(url).status_code == expected


@pytest.mark.parametrize("url", [
    "/patients", "/patients/export", "/admin/audit", "/admin/alerts",
])
def test_logged_out_users_are_sent_to_login(client, url):
    response = client.get(url)
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_nurse_cannot_reach_administrator_page_and_sees_denied_page(client):
    login_as(client, "nurse")
    response = client.get("/admin/audit")
    assert response.status_code == 403
    assert b"Access denied" in response.data


def test_role_comes_from_database_not_session(app, client):
    # Log in as a doctor, then demote the account in the database. The very
    # next request must follow the database, not the old session.
    login_as(client, "doctor")
    assert client.get("/patients/export").status_code == 200
    with app.app_context():
        db = get_db()
        db.execute("UPDATE users SET role = 'nurse' WHERE username = 'dr_murphy'")
        db.commit()
    assert client.get("/patients/export").status_code == 403


def test_home_page_only_shows_links_the_role_may_use(client):
    login_as(client, "nurse")
    page = client.get("/").data
    assert b"Patient records" in page
    assert b"Audit logs" not in page