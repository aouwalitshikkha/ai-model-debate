"""Local OpenCode API-key management.

Credentials are kept in the ignored .env file and process environment. They are
never stored in SQLite, rendered back into HTML, or included in provider logs.
"""
import os
from pathlib import Path

from django.conf import settings
from dotenv import set_key, unset_key


ENV_KEY = "OPENCODE_API_KEY"
MAX_API_KEY_LENGTH = 4096


def _env_path():
    return Path(settings.BASE_DIR) / ".env"


def get_api_key():
    """Return the currently active key without exposing it to templates."""
    return os.environ.get(ENV_KEY, "").strip()


def save_api_key(api_key):
    """Persist a replacement key to .env and activate it for this process."""
    value = (api_key or "").strip()
    if not value:
        raise ValueError("Enter an OpenCode API key.")
    if len(value) > MAX_API_KEY_LENGTH:
        raise ValueError("The API key is too long.")
    if any(character in value for character in "\r\n\x00"):
        raise ValueError("The API key contains invalid characters.")

    env_path = _env_path()
    env_path.parent.mkdir(parents=True, exist_ok=True)
    result = set_key(str(env_path), ENV_KEY, value, quote_mode="always")
    if not result[0]:
        raise OSError("Could not save the OpenCode API key to the local .env file.")

    # Restrict file permissions on platforms that support POSIX modes.
    if os.name != "nt":
        env_path.chmod(0o600)
    os.environ[ENV_KEY] = value


def clear_api_key():
    """Remove the key from .env and deactivate it for this process."""
    env_path = _env_path()
    if env_path.exists():
        unset_key(str(env_path), ENV_KEY)
    os.environ.pop(ENV_KEY, None)
