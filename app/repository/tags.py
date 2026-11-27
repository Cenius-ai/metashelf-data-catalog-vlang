"""Flat tag vocabulary and dataset↔tag attachment."""

from __future__ import annotations

import sqlite3

from .. import models


def list_all(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute(
        "SELECT t.id, t.name, (SELECT COUNT(*) FROM dataset_tags dt WHERE dt.tag_id = t.id)"
        " AS usage_count FROM tags t ORDER BY t.name COLLATE NOCASE"
    ).fetchall()
    return [dict(row) for row in rows]


def get(conn: sqlite3.Connection, tag_id: int) -> dict | None:
    row = conn.execute("SELECT id, name FROM tags WHERE id = ?", (int(tag_id),)).fetchone()
    return dict(row) if row else None


def get_by_name(conn: sqlite3.Connection, name: str) -> dict | None:
    row = conn.execute(
        "SELECT id, name FROM tags WHERE name = ? COLLATE NOCASE", (name.strip(),)
    ).fetchone()
    return dict(row) if row else None


def create(conn: sqlite3.Connection, name: str) -> int:
    existing = get_by_name(conn, name)
    if existing is not None:
        return int(existing["id"])
    cursor = conn.execute(
        "INSERT INTO tags (name, created_at) VALUES (?, ?)",
        (name.strip(), models.to_iso()),
    )
    return int(cursor.lastrowid)


def attach(conn: sqlite3.Connection, dataset_id: int, tag_id: int) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO dataset_tags (dataset_id, tag_id) VALUES (?, ?)",
        (int(dataset_id), int(tag_id)),
    )


def detach(conn: sqlite3.Connection, dataset_id: int, tag_id: int) -> None:
    conn.execute(
        "DELETE FROM dataset_tags WHERE dataset_id = ? AND tag_id = ?",
        (int(dataset_id), int(tag_id)),
    )


def for_dataset(conn: sqlite3.Connection, dataset_id: int) -> list[dict]:
    rows = conn.execute(
        "SELECT t.id, t.name FROM dataset_tags dt JOIN tags t ON t.id = dt.tag_id"
        " WHERE dt.dataset_id = ? ORDER BY t.name COLLATE NOCASE",
        (int(dataset_id),),
    ).fetchall()
    return [dict(row) for row in rows]


DELETE_FOR_DATASET_SQL = "DELETE FROM dataset_tags WHERE dataset_id = ?"


def replace_with_ids(conn: sqlite3.Connection, dataset_id: int, tag_ids) -> None:
    """The edit/create form submits tag ids; the selection becomes the dataset's tags."""
    conn.execute(DELETE_FOR_DATASET_SQL, (int(dataset_id),))
    for tag_id in dict.fromkeys(int(tag_id) for tag_id in tag_ids):
        if get(conn, tag_id) is not None:
            attach(conn, dataset_id, tag_id)
