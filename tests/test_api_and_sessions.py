"""JSON API, server-side sessions and the query-usage ledger."""

from __future__ import annotations

from conftest import DEMO_EMAIL, csrf_token, login
from conftest import connect


# --------------------------------------------------------------------------- #
# /api/datasets
# --------------------------------------------------------------------------- #


def test_api_requires_a_session_cookie(client):
    response = client.get("/api/datasets")
    assert response.status_code == 401
    payload = response.json()
    assert payload["error"] == "authentication required"
    assert payload["login"] == "/login"


def test_api_returns_catalog_data_for_a_signed_in_request(client):
    assert login(client).status_code == 303
    response = client.get("/api/datasets")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")

    payload = response.json()
    assert payload["requested_by"] == DEMO_EMAIL
    assert payload["sort"] == "popular"
    assert payload["count"] == 8
    assert len(payload["datasets"]) == 8

    first = payload["datasets"][0]
    assert first["slug"] == "customer-orders"
    assert first["owner"]["name"] == "Cenius Demo"
    assert first["query_count"] == 4820
    assert first["column_count"] == 7
    assert "finance" in first["tags"]
    assert "Gross Merchandise Value" in first["terms"]
    assert first["url"] == "/datasets/customer-orders"
    assert first["archived"] is False

    # the archived dataset is not part of the default catalog listing
    assert "legacy-clickstream" not in [row["slug"] for row in payload["datasets"]]


def test_api_honours_search_filters_and_sort(client):
    login(client)

    by_tag = client.get("/api/datasets?tag=product").json()
    assert {row["slug"] for row in by_tag["datasets"]} == {
        "product-catalog",
        "inventory-levels",
    }

    by_query = client.get("/api/datasets?q=finance").json()
    assert {row["slug"] for row in by_query["datasets"]} == {
        "customer-orders",
        "billing-invoices",
    }

    recent = client.get("/api/datasets?sort=recent").json()
    assert recent["sort"] == "recent"
    assert recent["datasets"][0]["slug"] == "customer-lifetime-value"


# --------------------------------------------------------------------------- #
# Server-side sessions
# --------------------------------------------------------------------------- #


def test_sign_in_records_a_server_side_session(client):
    with connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 0

    assert login(client).status_code == 303

    with connect() as conn:
        rows = conn.execute("SELECT token, user_id FROM sessions").fetchall()
    assert len(rows) == 1
    assert rows[0]["user_id"] == 1  # the seeded demo admin


def test_sign_out_revokes_the_session_row(client):
    login(client)
    token = csrf_token(client, "/dashboard")
    client.post("/logout", data={"_csrf": token}, follow_redirects=False)

    with connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 0
    assert client.get("/dashboard", follow_redirects=False).status_code == 303


def test_deleting_the_session_row_logs_the_cookie_out(client):
    login(client)
    assert client.get("/dashboard").status_code == 200

    with connect() as conn:
        conn.execute("DELETE FROM sessions")

    response = client.get("/dashboard", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/login?next=/dashboard"
    assert client.get("/api/datasets").status_code == 401


# --------------------------------------------------------------------------- #
# Query-usage ledger
# --------------------------------------------------------------------------- #


def test_query_events_back_every_all_time_count(client):
    with connect() as conn:
        events = conn.execute("SELECT COUNT(*) FROM query_events").fetchone()[0]
        mismatches = conn.execute(
            "SELECT d.slug FROM datasets d"
            " WHERE d.query_count != ("
            "   SELECT COALESCE(SUM(e.query_count), 0) FROM query_events e"
            "   WHERE e.dataset_id = d.id)"
        ).fetchall()
        sources = conn.execute("SELECT DISTINCT source FROM query_events").fetchall()
        span = conn.execute("SELECT COUNT(DISTINCT occurred_at) FROM query_events").fetchone()[0]

    assert events >= 30
    assert mismatches == []  # the persisted total always equals the ledger sum
    assert len(sources) > 1
    assert span >= 20  # roughly one month of daily batches


def test_dataset_detail_shows_the_last_query_timestamp(client):
    html = client.get("/datasets/customer-orders").text
    assert "Last query" in html
    assert "—" not in html.split("Last query")[1][:120]


def test_query_events_repository_aggregates(client):
    from app.repository import query_events as query_events_repo

    with connect() as conn:
        dataset_id = conn.execute(
            "SELECT id FROM datasets WHERE slug = 'web-events'"
        ).fetchone()[0]
        total = query_events_repo.total_for_dataset(conn, dataset_id)
        latest = query_events_repo.latest_for_dataset(conn, dataset_id)
        recent = query_events_repo.recent_for_dataset(conn, dataset_id, limit=5)
        persisted = conn.execute(
            "SELECT query_count FROM datasets WHERE id = ?", (dataset_id,)
        ).fetchone()[0]

    assert total == persisted == 3204
    assert latest is not None
    assert len(recent) == 5
    assert recent[0]["occurred_at"] >= recent[-1]["occurred_at"]
