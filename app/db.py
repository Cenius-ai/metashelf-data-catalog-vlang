"""Thin SQLite access layer: connections, schema bootstrap and transactions.

Every database touch in the app goes through :func:`transaction`, which keeps
``PRAGMA foreign_keys`` on and commits (or rolls back) exactly once per request.
Statement text is always a module-level literal — no SQL string is ever built
from values at call time (values are bound as parameters instead).
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from . import config

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"

#: Literal teardown statements used when rebuilding the demo database.
#: Views go first because they reference the tables below.
DROP_STATEMENTS = (
    "DROP VIEW IF EXISTS ownership_request_overview",
    "DROP VIEW IF EXISTS dataset_overview",
    "DROP TABLE IF EXISTS sessions",
    "DROP TABLE IF EXISTS query_events",
    "DROP TABLE IF EXISTS ownership_requests",
    "DROP TABLE IF EXISTS dataset_glossary_terms",
    "DROP TABLE IF EXISTS dataset_tags",
    "DROP TABLE IF EXISTS dataset_columns",
    "DROP TABLE IF EXISTS datasets",
    "DROP TABLE IF EXISTS glossary_terms",
    "DROP TABLE IF EXISTS tags",
    "DROP TABLE IF EXISTS users",
)


def connect(db_path: Path | str | None = None) -> sqlite3.Connection:
    path = Path(db_path) if db_path is not None else config.database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


@contextmanager
def transaction(db_path: Path | str | None = None) -> Iterator[sqlite3.Connection]:
    """Commit on success, roll back on failure, always close."""
    conn = connect(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_schema(db_path: Path | str | None = None) -> None:
    conn = connect(db_path)
    try:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        conn.commit()
    finally:
        conn.close()


def drop_all(db_path: Path | str | None = None) -> None:
    conn = connect(db_path)
    try:
        conn.execute("PRAGMA foreign_keys = OFF")
        for statement in DROP_STATEMENTS:
            conn.execute(statement)
        conn.commit()
    finally:
        conn.close()


def rebuild_schema(db_path: Path | str | None = None) -> None:
    drop_all(db_path)
    init_schema(db_path)
