"""Shared glossary vocabulary: terms, creators and the datasets using them."""

from __future__ import annotations

import sqlite3

from .. import models


def list_terms(conn: sqlite3.Connection) -> list[dict]:
    """Every term with its creator and the datasets that use it."""
    rows = conn.execute(
        "SELECT g.id, g.term, g.definition, g.created_at, u.display_name AS creator_name"
        " FROM glossary_terms g JOIN users u ON u.id = g.created_by"
        " ORDER BY g.term COLLATE NOCASE"
    ).fetchall()
    terms = [dict(row) for row in rows]
    if not terms:
        return terms

    usage: dict[int, list[dict]] = {int(term["id"]): [] for term in terms}
    for row in conn.execute(
        "SELECT dg.term_id, d.slug, d.name FROM dataset_glossary_terms dg"
        " JOIN datasets d ON d.id = dg.dataset_id WHERE d.archived_at IS NULL"
        " ORDER BY d.name COLLATE NOCASE"
    ):
        usage.setdefault(int(row["term_id"]), []).append(
            {"slug": row["slug"], "name": row["name"]}
        )
    for term in terms:
        term["datasets"] = usage.get(int(term["id"]), [])
    return terms


def get(conn: sqlite3.Connection, term_id: int) -> dict | None:
    row = conn.execute(
        "SELECT id, term, definition FROM glossary_terms WHERE id = ?", (int(term_id),)
    ).fetchone()
    return dict(row) if row else None


def get_by_name(conn: sqlite3.Connection, term: str) -> dict | None:
    row = conn.execute(
        "SELECT id, term, definition FROM glossary_terms WHERE term = ? COLLATE NOCASE",
        ((term or "").strip(),),
    ).fetchone()
    return dict(row) if row else None


def create(conn: sqlite3.Connection, *, term: str, definition: str, created_by: int) -> int:
    cursor = conn.execute(
        "INSERT INTO glossary_terms (term, definition, created_by, created_at)"
        " VALUES (?, ?, ?, ?)",
        (term.strip(), definition.strip(), int(created_by), models.to_iso()),
    )
    return int(cursor.lastrowid)


def for_dataset(conn: sqlite3.Connection, dataset_id: int) -> list[dict]:
    rows = conn.execute(
        "SELECT g.id, g.term FROM dataset_glossary_terms dg"
        " JOIN glossary_terms g ON g.id = dg.term_id WHERE dg.dataset_id = ?"
        " ORDER BY g.term COLLATE NOCASE",
        (int(dataset_id),),
    ).fetchall()
    return [dict(row) for row in rows]


def attach(conn: sqlite3.Connection, dataset_id: int, term_id: int) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO dataset_glossary_terms (dataset_id, term_id) VALUES (?, ?)",
        (int(dataset_id), int(term_id)),
    )


def detach(conn: sqlite3.Connection, dataset_id: int, term_id: int) -> None:
    conn.execute(
        "DELETE FROM dataset_glossary_terms WHERE dataset_id = ? AND term_id = ?",
        (int(dataset_id), int(term_id)),
    )


def count(conn: sqlite3.Connection) -> int:
    return int(conn.execute("SELECT COUNT(*) FROM glossary_terms").fetchone()[0])
