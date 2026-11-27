"""Catalog: deterministic ordering, search, filters and empty states."""

from __future__ import annotations

import re

from conftest import connect

LINK_PATTERN = re.compile(r'href="/datasets/([a-z0-9-]+)"')

POPULAR_EXPECTED = [
    "customer-orders",
    "product-catalog",
    "billing-invoices",
    "web-events",
    "marketing-attribution",
    "inventory-levels",
    "support-tickets",
    "customer-lifetime-value",
]

RECENT_FIRST = "customer-lifetime-value"


def ordered_slugs(html: str) -> list[str]:
    seen: list[str] = []
    for slug in LINK_PATTERN.findall(html):
        if slug not in seen:
            seen.append(slug)
    return seen


def test_catalog_defaults_to_popular_ordering(client):
    html = client.get("/catalog").text
    assert ordered_slugs(html)[: len(POPULAR_EXPECTED)] == POPULAR_EXPECTED
    assert 'aria-pressed="true">Popular' in html.replace("\n", "")
    assert "Recent" in html


def test_equal_query_counts_break_by_creation_date(client):
    """web-events and billing-invoices both have 3204 queries."""
    slugs = ordered_slugs(client.get("/catalog").text)
    assert "billing-invoices" in slugs and "web-events" in slugs
    assert slugs.index("billing-invoices") < slugs.index("web-events")


def test_recent_toggle_reorders_and_marks_itself_active(client):
    html = client.get("/catalog?sort=recent").text
    assert ordered_slugs(html)[0] == RECENT_FIRST
    assert 'aria-pressed="true">Recent' in html.replace("\n", "")


def test_unknown_sort_value_falls_back_to_popular(client):
    response = client.get("/catalog?sort=banana")
    assert response.status_code == 200
    assert ordered_slugs(response.text)[:2] == POPULAR_EXPECTED[:2]


def test_search_matches_name_and_description(client):
    html = client.get("/catalog?q=inventory").text
    slugs = ordered_slugs(html)
    assert slugs == ["inventory-levels"]


def test_search_matches_tag_names(client):
    html = client.get("/catalog?q=finance").text
    slugs = ordered_slugs(html)
    assert set(slugs) == {"customer-orders", "billing-invoices"}


def test_search_matches_glossary_terms(client):
    html = client.get("/catalog?q=churn").text
    assert ordered_slugs(html) == ["customer-lifetime-value"]


def test_tag_filter_limits_the_listing(client):
    html = client.get("/catalog?tag=finance").text
    assert set(ordered_slugs(html)) == {"customer-orders", "billing-invoices"}
    assert "2 datasets match" in html


def test_no_match_state_differs_from_first_run_state(client):
    html = client.get("/catalog?q=zzzz-nothing").text
    assert "No datasets match that search" in html
    assert "Nothing catalogued yet" not in html
    assert "Clear search" in html


def test_empty_catalog_shows_first_run_state(client):
    with connect() as conn:
        conn.execute("DELETE FROM datasets")
    html = client.get("/catalog").text
    assert "Nothing catalogued yet" in html
    assert "dataset" in html.lower()


def test_archived_dataset_is_hidden_from_the_catalog(client):
    html = client.get("/catalog").text
    assert "legacy-clickstream" not in html
    detail = client.get("/datasets/legacy-clickstream")
    assert detail.status_code == 200
    assert "Archived" in detail.text
