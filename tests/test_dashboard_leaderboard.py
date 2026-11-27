"""Dashboard, leaderboard and the shared deterministic ordering."""

from __future__ import annotations

import re

from conftest import csrf_token, login
from conftest import connect

LINK_PATTERN = re.compile(r'href="/datasets/([a-z0-9-]+)"')


def ordered_slugs(html: str) -> list[str]:
    seen: list[str] = []
    for slug in LINK_PATTERN.findall(html):
        if slug not in seen:
            seen.append(slug)
    return seen


def test_dashboard_lists_owned_gained_and_requests(signed_in):
    client, _ = signed_in
    html = client.get("/dashboard").text
    assert "My datasets" in html
    assert "Customer Orders" in html                       # owned
    assert "Inventory Levels" in html                      # gained via approved request
    assert "Approved" in html                              # request status rendered
    assert "Customer Lifetime Value" in html               # outgoing pending request
    assert "Top 10 by usage" in html
    assert 'href="/datasets/customer-orders"' in html      # strip links into details


def test_dashboard_requires_sign_in(client):
    response = client.get("/dashboard", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/login?next=/dashboard"


def test_new_account_dashboard_shows_the_create_first_dataset_card(client):
    token = csrf_token(client, "/signup")
    client.post(
        "/signup",
        data={
            "_csrf": token,
            "display_name": "Lena Fischer",
            "email": "lena.fischer@metashelf.dev",
            "password": "a-good-password",
        },
    )
    html = client.get("/dashboard").text
    assert "You do not own any datasets yet" in html
    assert 'href="/datasets/new"' in html


def test_leaderboard_matches_catalog_popular_order(client):
    leaderboard = ordered_slugs(client.get("/leaderboard").text)
    catalog = ordered_slugs(client.get("/catalog?sort=popular").text)
    assert leaderboard[: len(catalog)] == catalog
    assert leaderboard[0] == "customer-orders"
    # the tied pair keeps the same relative order in both views
    assert leaderboard.index("billing-invoices") < leaderboard.index("web-events")


def test_leaderboard_renders_ranks_and_query_counts(client):
    html = client.get("/leaderboard").text
    assert "Popularity leaderboard" in html
    assert "4820" in html
    assert 'class="rank rank--top"' in html


def test_empty_leaderboard_state(client):
    with connect() as conn:
        conn.execute("DELETE FROM datasets")
    html = client.get("/leaderboard").text
    assert "The leaderboard is empty" in html


def test_home_redirects_by_session_state(client):
    anonymous = client.get("/", follow_redirects=False)
    assert anonymous.status_code == 303
    assert anonymous.headers["location"] == "/catalog"

    login(client)
    signed = client.get("/", follow_redirects=False)
    assert signed.headers["location"] == "/dashboard"


def test_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.text == "ok"


def test_security_headers_are_present(client):
    response = client.get("/catalog")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert "default-src 'self'" in response.headers["content-security-policy"]
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
