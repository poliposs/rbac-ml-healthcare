"""The app must refuse to start without a SECRET_KEY (fail closed)."""
import os

import pytest

from app import config, create_app

VARS = ("SECRET_KEY", "DATABASE_PATH", "SESSION_COOKIE_SECURE")


@pytest.fixture(autouse=True)
def isolated_env(monkeypatch, tmp_path):
    """Hide the developer's real environment and real .env from these tests."""
    saved = os.environ.copy()
    for name in VARS:
        monkeypatch.delenv(name, raising=False)
    # Point the loader at a .env inside the temp folder (absent unless a test writes it).
    monkeypatch.setattr(config, "ENV_FILE", tmp_path / ".env")
    yield tmp_path / ".env"
    # load_dotenv writes into os.environ; put it back exactly as it was.
    os.environ.clear()
    os.environ.update(saved)


def test_app_refuses_to_start_without_secret_key():
    with pytest.raises(RuntimeError, match="SECRET_KEY is not set"):
        create_app()


def test_app_refuses_to_start_with_blank_secret_key_in_env_file(isolated_env):
    isolated_env.write_text("SECRET_KEY=\n")
    with pytest.raises(RuntimeError, match="SECRET_KEY is not set"):
        create_app()


def test_secret_key_is_read_from_env_file(isolated_env):
    isolated_env.write_text("SECRET_KEY=from-env-file\n")
    assert config.load_config()["SECRET_KEY"] == "from-env-file"


def test_real_environment_overrides_env_file(isolated_env, monkeypatch):
    isolated_env.write_text("SECRET_KEY=from-env-file\n")
    monkeypatch.setenv("SECRET_KEY", "from-real-env")
    assert config.load_config()["SECRET_KEY"] == "from-real-env"


def test_session_cookie_secure_defaults_to_true(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "test-only")
    assert config.load_config()["SESSION_COOKIE_SECURE"] is True


def test_session_cookie_secure_can_be_turned_off_in_env_file(isolated_env):
    isolated_env.write_text("SECRET_KEY=test-only\nSESSION_COOKIE_SECURE=false\n")
    assert config.load_config()["SESSION_COOKIE_SECURE"] is False
