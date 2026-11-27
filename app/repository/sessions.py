"""Server-side session records behind the signed session cookie.

The cookie carries only an opaque token; this table is the authority on whether
that token is still valid, so signing out (or deleting the row) revokes the
session server-side even if the cookie is replayed.
"""

from __future__ import annotations

import secrets
import sqlite3
from datetime import timedelta

from .. import models

INSERT_SQL = """
INSERT INTO sessions (token, user_id, created_at, expires_at)
VALUES (?, ?, ?, ?)
"""

VALID_SQL = """
SELECT id, token, user_id, created_at, expires_at
FROM sessions WHERE token = ? AND expires_at > ?
"""

BY_TOKEN_SQL = "SELECT id, token, user_id, created_at, expires_at FROM sessions WHERE token = ?"
DELETE_SQL = "DELETE FROM sessions WHERE token = ?"
PURGE_SQL = "DELETE FROM sessions WHERE expires_at <= ?"
COUNT_SQL = "SELECT COUNT(*) FROM sessions"


def create(conn: sqlite3.Connection, user_id: int, ttl_seconds: int) -> str:
    """Issue a fresh opaque session token for the user and return it."""
    token = secrets.token_urlsafe(32)
    issued = models.utc_now()
    conn.execute(
        INSERT_SQL,
        (
            token,
            int(user_id),
            models.to_iso(issued),
            models.to_iso(issued + timedelta(seconds=int(ttl_seconds))),
        ),
    )
    return token


def get_valid(conn: sqlite3.Connection, token: str) -> dict | None:
    """The session row for a token, or None when it is unknown or expired."""
    if not token:
        return None
    row = conn.execute(VALID_SQL, (token, models.to_iso())).fetchone()
    return dict(row) if row else None


def get_by_token(conn: sqlite3.Connection, token: str) -> dict | None:
    row = conn.execute(BY_TOKEN_SQL, (token,)).fetchone()
    return dict(row) if row else None


def delete(conn: sqlite3.Connection, token: str) -> None:
    conn.execute(DELETE_SQL, (token,))


def delete_expired(conn: sqlite3.Connection) -> None:
    conn.execute(PURGE_SQL, (models.to_iso(),))


def count(conn: sqlite3.Connection) -> int:
    return int(conn.execute(COUNT_SQL).fetchone()[0])
