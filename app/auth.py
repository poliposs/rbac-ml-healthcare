"""Authentication: login, logout and session handling.

Security decisions (each one is a likely viva question):
- Passwords are hashed with Argon2 and never stored in plain text.
- All SQL uses ? placeholders (parameterised queries) to prevent SQL injection.
- One generic error message for "no such user" and "wrong password", so an
  attacker cannot discover which usernames exist.
- session.clear() on login prevents session fixation.
- Every login attempt, successful or not, is written to login_attempts.
"""
import functools
import secrets
from datetime import datetime, timezone

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from flask import (
    Blueprint, flash, g, redirect, render_template, request, session, url_for,
)

from .db import get_db

bp = Blueprint("auth", __name__)
ph = PasswordHasher()


def utc_now():
    """ISO 8601 timestamp in UTC (the format used in every table)."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def record_login_attempt(username, user_id, success):
    db = get_db()
    db.execute(
        "INSERT INTO login_attempts"
        " (timestamp, username_attempted, user_id, success, ip_address)"
        " VALUES (?, ?, ?, ?, ?)",
        (utc_now(), username, user_id, 1 if success else 0, request.remote_addr),
    )
    db.commit()


@bp.route("/login", methods=("GET", "POST"))
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        db = get_db()
        user = db.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()

        password_ok = False
        if user is not None and user["is_active"]:
            try:
                ph.verify(user["password_hash"], password)
                password_ok = True
            except (VerifyMismatchError, InvalidHashError):
                password_ok = False

        record_login_attempt(username, user["id"] if user else None, password_ok)

        if password_ok:
            session.clear()                       # prevents session fixation
            session["user_id"] = user["id"]
            session["sid"] = secrets.token_hex(16)  # session ID used by access logging (Step 3)
            session.permanent = True              # applies the 30-minute lifetime
            return redirect(url_for("index"))

        flash("Invalid username or password.")    # same message for every failure

    return render_template("login.html")


@bp.post("/logout")
def logout():
    # POST only, so CSRF protection covers it and a link on another site
    # cannot log the user out.
    session.clear()
    return redirect(url_for("auth.login"))


@bp.before_app_request
def load_logged_in_user():
    """Runs before every request: puts the current user (or None) on g.user."""
    user_id = session.get("user_id")
    if user_id is None:
        g.user = None
    else:
        # Re-read from the database each time, so deactivating a user takes
        # effect immediately rather than when their session expires.
        g.user = get_db().execute(
            "SELECT * FROM users WHERE id = ? AND is_active = 1", (user_id,)
        ).fetchone()


def login_required(view):
    @functools.wraps(view)
    def wrapped_view(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapped_view