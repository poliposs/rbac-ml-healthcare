"""Seeds synthetic demo data (no real data, ever).

Run with:
    flask --app app seed-users      (departments + three users)
    flask --app app seed-patients   (also seeds users, then fake patients)
Both are safe to run twice: nothing is duplicated.
"""
import click
from argon2 import PasswordHasher

from .db import get_db
from .util import utc_now

DEPARTMENTS = ["Cardiology", "Oncology", "A&E"]

# Demo-only credentials for fictional users. They appear in source code on
# purpose and must never be reused anywhere real. The database stores hashes only.
DEMO_USERS = [
    ("dr_murphy", "Demo-Doctor-1!", "doctor", "Cardiology"),
    ("nurse_kelly", "Demo-Nurse-1!", "nurse", "Cardiology"),
    ("admin_walsh", "Demo-Admin-1!", "admin", None),
]

# Entirely fictional patients: (name, date of birth, diagnosis, department).
DEMO_PATIENTS = [
    ("Aoife Brennan", "1958-03-14", "Hypertension", "Cardiology"),
    ("Liam Doherty", "1971-11-02", "Atrial fibrillation", "Cardiology"),
    ("Niamh Gallagher", "1949-07-21", "Heart failure", "Cardiology"),
    ("Conor Fitzgerald", "1965-01-30", "Angina", "Cardiology"),
    ("Sinead Maguire", "1983-09-09", "Arrhythmia", "Cardiology"),
    ("Declan Ryan", "1952-05-17", "Coronary artery disease", "Cardiology"),
    ("Orla Kavanagh", "1990-12-25", "Cardiomyopathy", "Cardiology"),
    ("Eoin Walsh", "1944-04-04", "Lymphoma", "Oncology"),
    ("Ciara Lynch", "1977-08-12", "Breast cancer", "Oncology"),
    ("Darragh Nolan", "1999-02-28", "Fractured wrist", "A&E"),
    ("Roisin Byrne", "2001-06-06", "Asthma attack", "A&E"),
    ("Tadhg Coleman", "1986-10-19", "Minor burns", "A&E"),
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


def _department_id(db, name):
    return db.execute("SELECT id FROM departments WHERE name = ?", (name,)).fetchone()["id"]


def seed_patients():
    seed_users()  # departments and users must exist first
    db = get_db()

    if db.execute("SELECT COUNT(*) FROM patients").fetchone()[0] == 0:
        for name, dob, diagnosis, dept_name in DEMO_PATIENTS:
            db.execute(
                "INSERT INTO patients"
                " (department_id, name_enc, dob_enc, diagnosis_enc, created_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (_department_id(db, dept_name), name.encode("utf-8"),
                 dob.encode("utf-8"), diagnosis.encode("utf-8"), utc_now()),
            )

    # The doctor and the nurse are each assigned the first five Cardiology
    # patients. "Outside assigned patients" is a signal detection can use.
    cardiology = _department_id(db, "Cardiology")
    assigned = db.execute(
        "SELECT id FROM patients WHERE department_id = ? ORDER BY id LIMIT 5",
        (cardiology,),
    ).fetchall()
    for username in ("dr_murphy", "nurse_kelly"):
        user_id = db.execute(
            "SELECT id FROM users WHERE username = ?", (username,)
        ).fetchone()["id"]
        for patient in assigned:
            db.execute(
                "INSERT OR IGNORE INTO patient_assignments"
                " (user_id, patient_id, assigned_at) VALUES (?, ?, ?)",
                (user_id, patient["id"], utc_now()),
            )
    db.commit()


@click.command("seed-users")
def seed_users_command():
    seed_users()
    click.echo("Demo users seeded.")


@click.command("seed-patients")
def seed_patients_command():
    seed_patients()
    click.echo("Demo patients seeded.")


def init_app(app):
    app.cli.add_command(seed_users_command)
    app.cli.add_command(seed_patients_command)