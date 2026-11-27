"""User lookups and creation."""

from __future__ import annotations

import sqlite3

from .. import models, security

BY_ID_SQL = "SELECT id, email, display_name, is_admin, created_at FROM users WHERE id = ?"
BY_EMAIL_SQL = "SELECT * FROM users WHERE email = ? COLLATE NOCASE"
BY_USERNAME_SQL = "SELECT * FROM users WHERE email LIKE ? ESCAPE '\\' COLLATE NOCASE LIMIT 2"
EMAIL_EXISTS_SQL = "SELECT id FROM users WHERE email = ? COLLATE NOCASE"
COUNT_SQL = "SELECT COUNT(*) FROM users"
LIST_SQL = "SELECT id, email, display_name, is_admin, created_at FROM users ORDER BY display_name"

INSERT_SQL = """
INSERT INTO users (email, password_hash, display_name, is_admin, created_at)
VALUES (?, ?, ?, ?, ?)
"""


def get_by_id(conn: sqlite3.Connection, user_id: int) -> dict | None:
    row = conn.execute(BY_ID_SQL, (int(user_id),)).fetchone()
    return dict(row) if row else None


def get_by_email(conn: sqlite3.Connection, email: str) -> dict | None:
    row = conn.execute(BY_EMAIL_SQL, (email.strip(),)).fetchone()
    return dict(row) if row else None


def find_for_login(conn: sqlite3.Connection, identifier: str) -> dict | None:
    """Login accepts the e-mail address, or a bare username (the e-mail local part)
    when exactly one account matches it."""
    identifier = (identifier or "").strip()
    if not identifier:
        return None
    found = get_by_email(conn, identifier)
    if found is not None:
        return found
    if "@" in identifier:
        return None
    username_pattern = identifier + "@%"
    rows = conn.execute(BY_USERNAME_SQL, (username_pattern,)).fetchall()
    return dict(rows[0]) if len(rows) == 1 else None


def email_exists(conn: sqlite3.Connection, email: str) -> bool:
    return conn.execute(EMAIL_EXISTS_SQL, (email.strip(),)).fetchone() is not None


def create_user(
    conn: sqlite3.Connection,
    *,
    email: str,
    display_name: str,
    password: str,
    is_admin: int = 0,
) -> int:
    cursor = conn.execute(
        INSERT_SQL,
        (
            email.strip().lower(),
            security.hash_password(password),
            display_name.strip(),
            int(is_admin),
            models.to_iso(),
        ),
    )
    return int(cursor.lastrowid)


def count(conn: sqlite3.Connection) -> int:
    return int(conn.execute(COUNT_SQL).fetchone()[0])


def list_all(conn: sqlite3.Connection) -> list[dict]:
    return [dict(row) for row in conn.execute(LIST_SQL).fetchall()]
