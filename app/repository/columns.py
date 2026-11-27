"""Typed schema columns attached to a dataset."""

from __future__ import annotations

import sqlite3


def list_for_dataset(conn: sqlite3.Connection, dataset_id: int) -> list[dict]:
    rows = conn.execute(
        "SELECT id, dataset_id, name, data_type, nullable, description, ordinal"
        " FROM dataset_columns WHERE dataset_id = ? ORDER BY ordinal, id",
        (int(dataset_id),),
    ).fetchall()
    return [dict(row) for row in rows]


def name_taken(
    conn: sqlite3.Connection, dataset_id: int, name: str, exclude_id: int | None = None
) -> bool:
    """Case-insensitive duplicate check, friendlier than the UNIQUE constraint."""
    row = conn.execute(
        "SELECT id FROM dataset_columns WHERE dataset_id = ? AND name = ? COLLATE NOCASE",
        (int(dataset_id), name.strip()),
    ).fetchone()
    if row is None:
        return False
    if exclude_id is not None and int(row["id"]) == int(exclude_id):
        return False
    return True


def add(
    conn: sqlite3.Connection,
    *,
    dataset_id: int,
    name: str,
    data_type: str,
    nullable: bool = True,
    description: str = "",
) -> int:
    next_ordinal = int(
        conn.execute(
            "SELECT COALESCE(MAX(ordinal), 0) + 1 FROM dataset_columns WHERE dataset_id = ?",
            (int(dataset_id),),
        ).fetchone()[0]
    )
    cursor = conn.execute(
        "INSERT INTO dataset_columns (dataset_id, name, data_type, nullable, description, ordinal)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (int(dataset_id), name.strip(), data_type, 1 if nullable else 0, description.strip(), next_ordinal),
    )
    return int(cursor.lastrowid)


def get(conn: sqlite3.Connection, column_id: int) -> dict | None:
    row = conn.execute(
        "SELECT * FROM dataset_columns WHERE id = ?", (int(column_id),)
    ).fetchone()
    return dict(row) if row else None


def delete(conn: sqlite3.Connection, column_id: int, dataset_id: int) -> None:
    conn.execute(
        "DELETE FROM dataset_columns WHERE id = ? AND dataset_id = ?",
        (int(column_id), int(dataset_id)),
    )
    renumber(conn, dataset_id)


def renumber(conn: sqlite3.Connection, dataset_id: int) -> None:
    rows = conn.execute(
        "SELECT id FROM dataset_columns WHERE dataset_id = ? ORDER BY ordinal, id",
        (int(dataset_id),),
    ).fetchall()
    for position, row in enumerate(rows, start=1):
        conn.execute(
            "UPDATE dataset_columns SET ordinal = ? WHERE id = ?", (position, int(row["id"]))
        )


def count_for_dataset(conn: sqlite3.Connection, dataset_id: int) -> int:
    return int(
        conn.execute(
            "SELECT COUNT(*) FROM dataset_columns WHERE dataset_id = ?", (int(dataset_id),)
        ).fetchone()[0]
    )
