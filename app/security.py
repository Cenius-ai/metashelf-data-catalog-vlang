"""Password hashing, session helpers, CSRF tokens and login throttling."""

from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
import sqlite3
import time

from . import config

logger = logging.getLogger("metashelf.security")

PBKDF2_ITERATIONS = 260_000
PBKDF2_ALGORITHM = "pbkdf2_sha256"
MIN_PASSWORD_LENGTH = 8

# --------------------------------------------------------------------------- #
# Passwords
# --------------------------------------------------------------------------- #


def hash_password(password: str) -> str:
    """PBKDF2-HMAC-SHA256 with a per-password random salt (stdlib only)."""
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"{PBKDF2_ALGORITHM}${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str | None) -> bool:
    if not password or not stored:
        return False
    try:
        algorithm, iterations, salt_hex, digest_hex = stored.split("$")
        iterations_int = int(iterations)
    except (ValueError, TypeError):
        return False
    if algorithm != PBKDF2_ALGORITHM:
        return False
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), iterations_int
    )
    return hmac.compare_digest(digest.hex(), digest_hex)


# --------------------------------------------------------------------------- #
# Session / current user
# --------------------------------------------------------------------------- #


class LoginRequired(Exception):
    """Raised by a protected view; rendered as a redirect to /login?next=...."""

    def __init__(self, next_path: str = "/dashboard") -> None:
        self.next_path = next_path or "/dashboard"
        super().__init__("login required")


class Forbidden(Exception):
    """Raised when the owner-or-admin guard fails; rendered as the 403 page."""

    def __init__(self, detail: str = "") -> None:
        self.detail = detail
        super().__init__("forbidden")


def current_user(request, conn: sqlite3.Connection) -> dict | None:
    """Resolve the signed-in user from the session record behind the cookie.

    The cookie holds only an opaque token; if the matching row in ``sessions``
    is missing or expired the session is over (sign-out and revocation work
    server-side, a replayed cookie included).
    """
    from .repository import sessions as sessions_repo
    from .repository import users as users_repo

    token = request.session.get("session_token")
    if not token:
        return None
    session_row = sessions_repo.get_valid(conn, str(token))
    if session_row is None:
        request.session.clear()
        return None
    user = users_repo.get_by_id(conn, int(session_row["user_id"]))
    if user is None:  # account removed since the session was issued
        sessions_repo.delete(conn, str(token))
        request.session.clear()
    return user


def require_user(request, conn: sqlite3.Connection) -> dict:
    user = current_user(request, conn)
    if user is None:
        target = request.url.path
        if request.url.query:
            target = f"{target}?{request.url.query}"
        raise LoginRequired(target)
    return user


def sign_in(request, conn: sqlite3.Connection, user: dict) -> None:
    """Rotate the cookie session and record it server-side."""
    from .repository import sessions as sessions_repo

    request.session.clear()
    sessions_repo.delete_expired(conn)
    request.session["session_token"] = sessions_repo.create(
        conn, int(user["id"]), config.SESSION_MAX_AGE
    )


def sign_out(request, conn: sqlite3.Connection) -> None:
    from .repository import sessions as sessions_repo

    token = request.session.get("session_token")
    if token:
        sessions_repo.delete(conn, str(token))
    request.session.clear()


def require_owner_or_admin(user: dict, dataset: dict) -> None:
    """The single authorisation rule for dataset mutations."""
    if int(dataset["owner_id"]) == int(user["id"]) or int(user.get("is_admin") or 0) == 1:
        return
    raise Forbidden()


def can_manage(user: dict | None, dataset: dict) -> bool:
    if not user:
        return False
    return int(dataset["owner_id"]) == int(user["id"]) or int(user.get("is_admin") or 0) == 1


def is_admin(user: dict | None) -> bool:
    return bool(user) and int(user.get("is_admin") or 0) == 1


# --------------------------------------------------------------------------- #
# CSRF
# --------------------------------------------------------------------------- #


class CsrfError(Exception):
    pass


def csrf_token(request) -> str:
    token = request.session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        request.session["csrf_token"] = token
    return token


def validate_csrf(request, submitted: str | None) -> None:
    expected = request.session.get("csrf_token")
    if not expected or not submitted or not hmac.compare_digest(str(submitted), str(expected)):
        raise CsrfError("form token missing or expired")


# --------------------------------------------------------------------------- #
# Login throttling (single-process, windowed; counters are server-side only)
# --------------------------------------------------------------------------- #

_attempts: dict[str, list[float]] = {}


def _prune(now: float) -> None:
    for key in list(_attempts):
        fresh = [stamp for stamp in _attempts[key] if now - stamp < config.LOGIN_ATTEMPT_WINDOW]
        if fresh:
            _attempts[key] = fresh
        else:
            del _attempts[key]


def login_attempts_allowed(key: str) -> bool:
    now = time.time()
    _prune(now)
    return len(_attempts.get(key, [])) < config.LOGIN_ATTEMPT_LIMIT


def record_login_failure(key: str) -> None:
    _attempts.setdefault(key, []).append(time.time())


def clear_login_failures(key: str) -> None:
    _attempts.pop(key, None)


def redirect_target(candidate: str | None, fallback: str = "/dashboard") -> str:
    """Only same-origin, path-shaped targets are honoured (open-redirect guard)."""
    if not candidate:
        return fallback
    target = candidate.strip()
    if not target.startswith("/") or target.startswith("//") or "\\" in target:
        return fallback
    if target in ("/login", "/signup", "/logout"):
        return fallback
    return target
