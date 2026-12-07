"""Runtime configuration, read from environment variables.

Values can also come from a local .env file in the project root (never
committed; see .env.example). Real environment variables win over .env.

SECRET_KEY has no default on purpose: a hard-coded key would let anyone who
reads the source forge session cookies. The app refuses to start without one.
"""
import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = PROJECT_ROOT / ".env"


def load_config():
    # override=False: a variable already set in the real environment is kept.
    # A missing .env file is not an error; the SECRET_KEY check below still runs.
    load_dotenv(ENV_FILE, override=False)

    secret_key = os.environ.get("SECRET_KEY")
    if not secret_key:
        raise RuntimeError(
            "SECRET_KEY is not set. Generate one with:\n"
            '  python -c "import secrets; print(secrets.token_hex(32))"\n'
            "and put it in .env or set it as an environment variable."
        )

    return {
        "SECRET_KEY": secret_key,
        "DATABASE_PATH": os.environ.get("DATABASE_PATH")
        or str(PROJECT_ROOT / "data" / "app.db"),
        # Idle sessions expire after 30 minutes (auth.login sets session.permanent).
        "PERMANENT_SESSION_LIFETIME": timedelta(minutes=30),
        # Session cookie hardening.
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        # Secure (HTTPS-only) unless explicitly switched off for local http.
        "SESSION_COOKIE_SECURE": os.environ.get("SESSION_COOKIE_SECURE", "true")
        .strip()
        .lower()
        not in ("false", "0"),
    }
