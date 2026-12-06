"""Seeds synthetic demo users (no real data, ever).

Run with:  flask --app app seed-users
Safe to run twice: existing usernames are skipped, not duplicated.
Step 7 (Wed) extends this with fake patients.
"""
import click
from argon2 import PasswordHasher

from .auth import utc_now
from .db import get_db

DEPARTMENTS = ["Cardiology", "Oncology", "A&E"]

# Demo-only credentials for fictional users. They appear in source code on
# purpose and must never be reused anywhere real. The database stores hashes only.
DEMO_USERS = [
    ("dr_murphy", "Demo-Doctor-1!", "doctor", "Cardiology"),
    ("nurse_kelly", "Demo-Nurse-1!", "nurse", "Cardiology"),
    ("admin_walsh", "Demo-Admin-1!", "admin", None),
]


def seed_users():
    db = get_db()
    ph = PasswordHasher()

    for name in DEPARTMENTS:
        db.execute("INSERT OR IGNORE INTO departments (name) VALUES (?)", (name,))

    for username, password, role, dept_name in DEMO_USERS:
        dept_id = None
        if dept_name is not None:
            dept_id = db.execute(
                "SELECT id FROM departments WHERE name = ?", (dept_name,)
            ).fetchone()["id"]
        db.execute(
            "INSERT OR IGNORE INTO users"
            " (username, password_hash, role, department_id, created_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (username, ph.hash(password), role, dept_id, utc_now()),
        )
    db.commit()


@click.command("seed-users")
def seed_users_command():
    seed_users()
    click.echo("Demo users seeded.")


def init_app(app):
    app.cli.add_command(seed_users_command)