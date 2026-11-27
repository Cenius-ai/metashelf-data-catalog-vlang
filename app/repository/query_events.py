"""The persisted query-usage ledger behind the popularity numbers.

One row per dataset/source/day batch. ``datasets.query_count`` stays the
all-time column the UI ranks on; this ledger is the record it is derived from
and the source of the "last query" timestamp on a dataset page.
"""

from __future__ import annotations

import sqlite3

from .. import models

SOURCES = ("warehouse", "bi", "notebook", "api")

INSERT_SQL = """
INSERT INTO query_events (dataset_id, user_id, occurred_at, source, query_count)
VALUES (?, ?, ?, ?, ?)
"""

TOTAL_SQL = "SELECT COALESCE(SUM(query_count), 0) FROM query_events WHERE dataset_id = ?"
LATEST_SQL = "SELECT MAX(occurred_at) FROM query_events WHERE dataset_id = ?"
RECENT_SQL = """
SELECT occurred_at, source, query_count
FROM query_events WHERE dataset_id = ?
ORDER BY occurred_at DESC
LIMIT ?
"""
COUNT_SQL = "SELECT COUNT(*) FROM query_events"
COUNT_FOR_DATASET_SQL = "SELECT COUNT(*) FROM query_events WHERE dataset_id = ?"


def record(
    conn: sqlite3.Connection,
    dataset_id: int,
    *,
    occurred_at: str | None = None,
    source: str = "warehouse",
    query_count: int = 1,
    user_id: int | None = None,
) -> int:
    cursor = conn.execute(
        INSERT_SQL,
        (
            int(dataset_id),
            int(user_id) if user_id is not None else None,
            occurred_at or models.to_iso(),
            source if source in SOURCES else "warehouse",
            max(int(query_count), 0),
        ),
    )
    return int(cursor.lastrowid)


def total_for_dataset(conn: sqlite3.Connection, dataset_id: int) -> int:
    return int(conn.execute(TOTAL_SQL, (int(dataset_id),)).fetchone()[0])


def latest_for_dataset(conn: sqlite3.Connection, dataset_id: int) -> str | None:
    value = conn.execute(LATEST_SQL, (int(dataset_id),)).fetchone()[0]
    return str(value) if value else None


def recent_for_dataset(
    conn: sqlite3.Connection, dataset_id: int, limit: int = 10
) -> list[dict]:
    rows = conn.execute(RECENT_SQL, (int(dataset_id), int(limit))).fetchall()
    return [dict(row) for row in rows]


def count(conn: sqlite3.Connection) -> int:
    return int(conn.execute(COUNT_SQL).fetchone()[0])


def count_for_dataset(conn: sqlite3.Connection, dataset_id: int) -> int:
    return int(conn.execute(COUNT_FOR_DATASET_SQL, (int(dataset_id),)).fetchone()[0])
