"""Runtime configuration, read from environment variables.

SECRET_KEY has no default on purpose: a hard-coded key would let anyone who
reads the source forge session cookies. The app refuses to start without one.
"""
import os
from datetime import timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_config():
    secret_key = os.environ.get("SECRET_KEY")
    if not secret_key:
        raise RuntimeError(
            "SECRET_KEY is not set. Generate one with:\n"
            '  python -c "import secrets; print(secrets.token_hex(32))"\n'
            "and set it as an environment variable before starting the app."
        )

    return {
        "SECRET_KEY": secret_key,
        "DATABASE_PATH": os.environ.get(
            "DATABASE_PATH", str(PROJECT_ROOT / "data" / "app.db")
        ),
        # Idle sessions expire after 30 minutes (auth.login sets session.permanent).
        "PERMANENT_SESSION_LIFETIME": timedelta(minutes=30),
        # Session cookie hardening.
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": os.environ.get("SESSION_COOKIE_SECURE", "1") == "1",
    }
