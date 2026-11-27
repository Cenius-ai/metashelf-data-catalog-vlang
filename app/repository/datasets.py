"""Dataset reads and writes, including search, ordering and chip hydration.

All statement text is a module-level literal. Optional filters are expressed as
SQL predicates that the caller switches on with bound flags (``? = 0 OR ...``),
so nothing is concatenated into the query string at run time.
"""

from __future__ import annotations

import sqlite3

from .. import models, ordering

#: One static statement covers browse + search + filters + sorting. Parameters,
#: in order: include_archived flag, has_search flag, four LIKE patterns,
#: has_tag flag, tag, has_term flag, term, sort key, row limit.
LIST_SQL = """
SELECT * FROM dataset_overview
WHERE (? = 1 OR archived_at IS NULL)
  AND (
        ? = ''
        OR name LIKE ? ESCAPE '\\'
        OR description LIKE ? ESCAPE '\\'
        OR EXISTS (
             SELECT 1 FROM dataset_tags dt JOIN tags t ON t.id = dt.tag_id
             WHERE dt.dataset_id = dataset_overview.id
               AND t.name LIKE ? ESCAPE '\\'
           )
        OR EXISTS (
             SELECT 1 FROM dataset_glossary_terms dg
             JOIN glossary_terms g ON g.id = dg.term_id
             WHERE dg.dataset_id = dataset_overview.id
               AND g.term LIKE ? ESCAPE '\\'
           )
      )
  AND (
        ? = ''
        OR EXISTS (
             SELECT 1 FROM dataset_tags dt JOIN tags t ON t.id = dt.tag_id
             WHERE dt.dataset_id = dataset_overview.id
               AND t.name = ? COLLATE NOCASE
           )
      )
  AND (
        ? = ''
        OR EXISTS (
             SELECT 1 FROM dataset_glossary_terms dg
             JOIN glossary_terms g ON g.id = dg.term_id
             WHERE dg.dataset_id = dataset_overview.id
               AND g.term = ? COLLATE NOCASE
           )
      )
ORDER BY
  CASE WHEN ? = 'popular' THEN query_count END DESC,
  created_at DESC,
  id DESC
LIMIT ?
"""

BY_SLUG_SQL = "SELECT * FROM dataset_overview WHERE slug = ?"
BY_ID_SQL = "SELECT * FROM dataset_overview WHERE id = ?"

OWNED_SQL = """
SELECT * FROM dataset_overview
WHERE owner_id = ?
ORDER BY query_count DESC, created_at DESC, id DESC
"""

GAINED_SQL = """
SELECT * FROM dataset_overview AS d
WHERE d.owner_id = ?
  AND EXISTS (
        SELECT 1 FROM ownership_requests r
        WHERE r.dataset_id = d.id AND r.requester_id = ? AND r.status = 'approved'
      )
ORDER BY d.query_count DESC, d.created_at DESC, d.id DESC
"""

COUNT_LIVE_SQL = "SELECT COUNT(*) FROM datasets WHERE archived_at IS NULL"
COUNT_ALL_SQL = "SELECT COUNT(*) FROM datasets"
UNIQUE_SLUG_SQL = "SELECT id FROM datasets WHERE slug = ?"

INSERT_SQL = """
INSERT INTO datasets (slug, name, description, owner_id, query_count,
                      archived_at, created_at, updated_at)
VALUES (?, ?, ?, ?, ?, NULL, ?, ?)
"""

UPDATE_SQL = """
UPDATE datasets SET name = ?, slug = ?, description = ?, updated_at = ?
WHERE id = ?
"""

ARCHIVE_SQL = "UPDATE datasets SET archived_at = ?, updated_at = ? WHERE id = ?"

TRANSFER_SQL = "UPDATE datasets SET owner_id = ?, updated_at = ? WHERE id = ?"

DATASET_TAGS_SQL = """
SELECT t.id, t.name FROM dataset_tags dt JOIN tags t ON t.id = dt.tag_id
WHERE dt.dataset_id = ?
ORDER BY t.name COLLATE NOCASE
"""

DATASET_TERMS_SQL = """
SELECT g.id, g.term FROM dataset_glossary_terms dg
JOIN glossary_terms g ON g.id = dg.term_id
WHERE dg.dataset_id = ?
ORDER BY g.term COLLATE NOCASE
"""

#: Datasets fetched per page; also used as the ``LIMIT`` bound for "no limit".
UNLIMITED = -1


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def hydrate(conn: sqlite3.Connection, rows: list[dict]) -> list[dict]:
    """Attach tag + glossary-term chips to each dataset."""
    for row in rows:
        dataset_id = int(row["id"])
        row["tags"] = [dict(tag) for tag in conn.execute(DATASET_TAGS_SQL, (dataset_id,))]
        row["terms"] = [dict(term) for term in conn.execute(DATASET_TERMS_SQL, (dataset_id,))]
    return rows


def list_datasets(
    conn: sqlite3.Connection,
    *,
    q: str | None = None,
    sort: str | None = None,
    tag: str | None = None,
    term: str | None = None,
    include_archived: bool = False,
    limit: int | None = None,
) -> list[dict]:
    search = (q or "").strip()
    pattern = f"%{_escape_like(search)}%" if search else ""
    tag_filter = (tag or "").strip()
    term_filter = (term or "").strip()

    params = (
        1 if include_archived else 0,
        pattern,
        pattern,
        pattern,
        pattern,
        pattern,
        tag_filter,
        tag_filter,
        term_filter,
        term_filter,
        ordering.normalise_sort(sort),
        int(limit) if limit else UNLIMITED,
    )
    rows = [dict(row) for row in conn.execute(LIST_SQL, params).fetchall()]
    return hydrate(conn, rows)


def leaderboard(conn: sqlite3.Connection, limit: int | None = None) -> list[dict]:
    """Exactly the catalog Popular ordering, restricted to live datasets."""
    return list_datasets(conn, sort=ordering.SORT_POPULAR, limit=limit)


def get_by_slug(conn: sqlite3.Connection, slug: str) -> dict | None:
    row = conn.execute(BY_SLUG_SQL, (slug,)).fetchone()
    if row is None:
        return None
    dataset = dict(row)
    hydrate(conn, [dataset])
    return dataset


def get_by_id(conn: sqlite3.Connection, dataset_id: int) -> dict | None:
    row = conn.execute(BY_ID_SQL, (int(dataset_id),)).fetchone()
    return dict(row) if row else None


def owned_by(conn: sqlite3.Connection, owner_id: int) -> list[dict]:
    rows = [dict(row) for row in conn.execute(OWNED_SQL, (int(owner_id),)).fetchall()]
    return hydrate(conn, rows)


def gained_via_requests(conn: sqlite3.Connection, user_id: int) -> list[dict]:
    """Datasets that moved to this user through an approved ownership request."""
    rows = [
        dict(row) for row in conn.execute(GAINED_SQL, (int(user_id), int(user_id))).fetchall()
    ]
    return hydrate(conn, rows)


def count_all(conn: sqlite3.Connection, include_archived: bool = False) -> int:
    statement = COUNT_ALL_SQL if include_archived else COUNT_LIVE_SQL
    return int(conn.execute(statement).fetchone()[0])


def unique_slug(conn: sqlite3.Connection, name: str, exclude_id: int | None = None) -> str:
    base = models.slugify(name)
    candidate = base
    suffix = 2
    while True:
        row = conn.execute(UNIQUE_SLUG_SQL, (candidate,)).fetchone()
        if row is None or (exclude_id is not None and int(row["id"]) == int(exclude_id)):
            return candidate
        candidate = f"{base}-{suffix}"
        suffix += 1


def create(
    conn: sqlite3.Connection,
    *,
    name: str,
    description: str,
    owner_id: int,
    query_count: int = 0,
    created_at: str | None = None,
) -> int:
    timestamp = created_at or models.to_iso()
    slug = unique_slug(conn, name)
    cursor = conn.execute(
        INSERT_SQL,
        (slug, name.strip(), description.strip(), int(owner_id), int(query_count), timestamp, timestamp),
    )
    return int(cursor.lastrowid)


def update(
    conn: sqlite3.Connection, dataset_id: int, *, name: str, description: str
) -> None:
    slug = unique_slug(conn, name, exclude_id=dataset_id)
    conn.execute(
        UPDATE_SQL, (name.strip(), slug, description.strip(), models.to_iso(), int(dataset_id))
    )


def set_archived(conn: sqlite3.Connection, dataset_id: int, archived: bool) -> None:
    conn.execute(
        ARCHIVE_SQL, (models.to_iso() if archived else None, models.to_iso(), int(dataset_id))
    )


def transfer_owner(conn: sqlite3.Connection, dataset_id: int, owner_id: int) -> None:
    conn.execute(TRANSFER_SQL, (int(owner_id), models.to_iso(), int(dataset_id)))
