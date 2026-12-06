import sqlite3
import pytest
from app import create_app
from app.db import init_db, get_db


@pytest.fixture
def app(tmp_path):
    app = create_app({
        "SECRET_KEY": "test-only",
        "DATABASE_PATH": str(tmp_path / "test.db"),
    })
    with app.app_context():
        init_db()
    return app


def test_all_tables_created(app):
    with app.app_context():
        rows = get_db().execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    names = {r["name"] for r in rows}
    assert {"users", "patients", "access_logs"} <= names


def test_foreign_keys_enforced(app):
    # user_id 999 doesn't exist; every other column is valid so the only
    # possible failure is the FK check (proves PRAGMA foreign_keys = ON).
    with app.app_context():
        db = get_db()
        with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
            db.execute(
                "INSERT INTO access_logs (timestamp, user_id, role, action, session_id, success)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                ("2026-01-01T00:00:00Z", 999, "doctor", "login", "sess-1", 1),
            )


def test_role_constraint_rejects_unknown_role(app):
    with app.app_context():
        db = get_db()
        with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
            db.execute(
                "INSERT INTO users (username, password_hash, role, created_at)"
                " VALUES (?, ?, ?, ?)",
                ("mallory", "x", "hacker", "2026-01-01T00:00:00Z"),
            )