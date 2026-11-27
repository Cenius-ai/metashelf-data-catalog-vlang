"""Ownership requests: one open request per dataset and requester.

Statement text is a module-level literal; filters are bound parameters.
"""

from __future__ import annotations

import sqlite3

from .. import models

BY_ID_SQL = "SELECT * FROM ownership_request_overview WHERE id = ?"

PENDING_FOR_SQL = """
SELECT * FROM ownership_request_overview
WHERE dataset_id = ? AND requester_id = ? AND status = 'pending'
"""

INCOMING_ALL_SQL = """
SELECT * FROM ownership_request_overview
WHERE requester_id != ?
ORDER BY CASE WHEN status = 'pending' THEN 0 ELSE 1 END, created_at DESC
"""

INCOMING_FOR_OWNER_SQL = """
SELECT * FROM ownership_request_overview
WHERE dataset_owner_id = ? AND requester_id != ?
ORDER BY CASE WHEN status = 'pending' THEN 0 ELSE 1 END, created_at DESC
"""

OUTGOING_SQL = """
SELECT * FROM ownership_request_overview
WHERE requester_id = ?
ORDER BY created_at DESC
"""

PENDING_COUNT_ALL_SQL = """
SELECT COUNT(*) FROM ownership_requests
WHERE status = 'pending' AND requester_id != ?
"""

PENDING_COUNT_FOR_OWNER_SQL = """
SELECT COUNT(*) FROM ownership_requests r
JOIN datasets d ON d.id = r.dataset_id
WHERE r.status = 'pending' AND d.owner_id = ? AND r.requester_id != ?
"""

INSERT_SQL = """
INSERT INTO ownership_requests (dataset_id, requester_id, message, status, created_at)
VALUES (?, ?, ?, 'pending', ?)
"""

APPROVE_SQL = """
UPDATE ownership_requests
SET status = 'approved', decided_at = ?, decided_by = ?
WHERE id = ?
"""

REJECT_SQL = """
UPDATE ownership_requests
SET status = 'rejected', decided_at = ?, decided_by = ?
WHERE id = ?
"""


class DuplicateRequest(Exception):
    """The requester already has an open request on this dataset."""


def create(
    conn: sqlite3.Connection, *, dataset_id: int, requester_id: int, message: str = ""
) -> int:
    existing = pending_for(conn, dataset_id, requester_id)
    if existing is not None:
        raise DuplicateRequest()
    try:
        cursor = conn.execute(
            INSERT_SQL,
            (int(dataset_id), int(requester_id), message.strip(), models.to_iso()),
        )
    except sqlite3.IntegrityError as exc:  # the unique partial index raced us
        raise DuplicateRequest() from exc
    return int(cursor.lastrowid)


def get(conn: sqlite3.Connection, request_id: int) -> dict | None:
    row = conn.execute(BY_ID_SQL, (int(request_id),)).fetchone()
    return dict(row) if row else None


def pending_for(conn: sqlite3.Connection, dataset_id: int, requester_id: int) -> dict | None:
    row = conn.execute(PENDING_FOR_SQL, (int(dataset_id), int(requester_id))).fetchone()
    return dict(row) if row else None


def incoming(conn: sqlite3.Connection, user: dict) -> list[dict]:
    """Requests awaiting this user's decision; an admin sees every request.

    A requester's own requests are excluded — nobody decides their own request.
    """
    if int(user.get("is_admin") or 0) == 1:
        rows = conn.execute(INCOMING_ALL_SQL, (int(user["id"]),)).fetchall()
    else:
        rows = conn.execute(
            INCOMING_FOR_OWNER_SQL, (int(user["id"]), int(user["id"]))
        ).fetchall()
    return [dict(row) for row in rows]


def outgoing(conn: sqlite3.Connection, requester_id: int) -> list[dict]:
    rows = conn.execute(OUTGOING_SQL, (int(requester_id),)).fetchall()
    return [dict(row) for row in rows]


def pending_incoming_count(conn: sqlite3.Connection, user: dict | None) -> int:
    if not user:
        return 0
    if int(user.get("is_admin") or 0) == 1:
        return int(conn.execute(PENDING_COUNT_ALL_SQL, (int(user["id"]),)).fetchone()[0])
    return int(
        conn.execute(
            PENDING_COUNT_FOR_OWNER_SQL, (int(user["id"]), int(user["id"]))
        ).fetchone()[0]
    )


def approve(conn: sqlite3.Connection, request: dict, decided_by: int) -> None:
    """Transfer ownership and stamp the decision in the same transaction."""
    from . import datasets as datasets_repo

    datasets_repo.transfer_owner(conn, int(request["dataset_id"]), int(request["requester_id"]))
    conn.execute(
        APPROVE_SQL, (models.to_iso(), int(decided_by), int(request["id"]))
    )


def reject(conn: sqlite3.Connection, request: dict, decided_by: int) -> None:
    conn.execute(REJECT_SQL, (models.to_iso(), int(decided_by), int(request["id"])))
