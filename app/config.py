"""Runtime configuration for Metashelf.

Every value is read from the environment with a development default, so a fresh
clone boots with no ``.env`` file at all.  A ``.env`` written by ``install.sh``
(today: a random SECRET_KEY) is loaded automatically if present.
"""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

#: Development fallback for the session signing key.  ``install.sh`` writes a
#: random key into ``.env`` on first run; this value only keeps a bare clone
#: bootable (never a real credential).
DEV_SECRET_KEY = "cenius-dev-6b1f4d9a72c8e30f"

SESSION_COOKIE = "metashelf_session"
SESSION_MAX_AGE = 14 * 24 * 60 * 60

#: Login throttling: attempts allowed per identity+client inside the window.
LOGIN_ATTEMPT_LIMIT = 12
LOGIN_ATTEMPT_WINDOW = 60


def load_dotenv(path: Path | None = None) -> None:
    """Load ``KEY=VALUE`` pairs from ``.env`` without pulling in a dependency."""
    env_path = path or (BASE_DIR / ".env")
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and value:
            os.environ.setdefault(key, value)


load_dotenv()


def secret_key() -> str:
    return os.environ.get("SECRET_KEY") or DEV_SECRET_KEY


def database_path() -> Path:
    """SQLite file location; relative values resolve against the project root."""
    raw = (os.environ.get("METASHELF_DB") or "metashelf.db").strip()
    path = Path(raw)
    if not path.is_absolute():
        path = BASE_DIR / path
    return path


def port() -> int:
    try:
        return int(os.environ.get("PORT") or 8000)
    except ValueError:
        return 8000


def host() -> str:
    return os.environ.get("HOST") or "0.0.0.0"
