"""Seed data integrity: counts, variety, idempotent rebuild and demo accounts."""

from __future__ import annotations

from app import db, seed
from conftest import DEMO_EMAIL, connect


def test_seed_creates_the_full_demo_catalog(client):
    with connect() as conn:
        users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        datasets = conn.execute("SELECT COUNT(*) FROM datasets WHERE archived_at IS NULL").fetchone()[0]
        archived = conn.execute("SELECT COUNT(*) FROM datasets WHERE archived_at IS NOT NULL").fetchone()[0]
        tags = conn.execute("SELECT COUNT(*) FROM tags").fetchone()[0]
        terms = conn.execute("SELECT COUNT(*) FROM glossary_terms").fetchone()[0]
        columns = conn.execute("SELECT COUNT(*) FROM dataset_columns").fetchone()[0]
        requests = conn.execute("SELECT COUNT(*) FROM ownership_requests").fetchone()[0]
        admins = conn.execute("SELECT COUNT(*) FROM users WHERE is_admin = 1").fetchone()[0]
    assert users == 6
    assert datasets == 8
    assert archived == 1
    assert tags >= 6
    assert terms == 6
    assert columns >= 30
    assert requests == 5
    assert admins == 2


def test_seed_query_counts_vary_and_include_a_tie(client):
    with connect() as conn:
        counts = [row[0] for row in conn.execute("SELECT query_count FROM datasets")]
    assert len(set(counts)) < len(counts)  # at least one tie
    assert max(counts) > min(counts)


def test_demo_account_hashes_through_the_real_auth_path(client):
    from app import security

    with connect() as conn:
        row = conn.execute(
            "SELECT password_hash, is_admin FROM users WHERE email = ?", (DEMO_EMAIL,)
        ).fetchone()
    assert row["is_admin"] == 1
    assert security.verify_password("cenius", row["password_hash"])
    assert not security.verify_password("wrong-password", row["password_hash"])


def test_reseeding_rebuilds_cleanly(db_path):
    db.rebuild_schema()
    with db.transaction() as conn:
        seed.populate(conn)
    seed.rebuild()

    with db.transaction() as conn:
        users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        datasets = conn.execute("SELECT COUNT(*) FROM datasets").fetchone()[0]
    assert users == 6
    assert datasets == 9


def test_ensure_seed_is_idempotent(db_path):
    import app.db as database

    database.init_schema()
    assert seed.ensure_seed() is True
    assert seed.ensure_seed() is False  # second boot does not duplicate data

    with database.transaction() as conn:
        assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 6


def test_schema_covers_the_full_entity_graph(client):
    expected = {
        "users",
        "sessions",
        "datasets",
        "dataset_columns",
        "tags",
        "dataset_tags",
        "glossary_terms",
        "dataset_glossary_terms",
        "query_events",
        "ownership_requests",
    }
    from app.db import DROP_STATEMENTS

    with connect() as conn:
        tables = {
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
    assert expected <= tables
    for table in expected:
        assert f"DROP TABLE IF EXISTS {table}" in DROP_STATEMENTS
