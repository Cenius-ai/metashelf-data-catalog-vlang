"""Schema columns, tags and glossary term assignment."""

from __future__ import annotations

from conftest import csrf_token, login
from conftest import connect


def column_names(html: str) -> list[str]:
    import re

    return re.findall(r"<code>([a-z0-9_]+)</code>", html)


def test_owner_can_add_a_column_and_it_persists(signed_in):
    client, token = signed_in
    response = client.post(
        "/datasets/customer-orders/columns",
        data={
            "_csrf": token,
            "name": "event_type",
            "data_type": "string",
            "description": "Type of the analytics event.",
            "nullable": "1",
        },
        follow_redirects=False,
    )
    assert response.status_code == 303
    html = client.get("/datasets/customer-orders").text
    assert "event_type" in html
    assert "event_type" in column_names(html)

    with connect() as conn:
        row = conn.execute(
            "SELECT ordinal, data_type FROM dataset_columns"
            " WHERE dataset_id = (SELECT id FROM datasets WHERE slug = 'customer-orders')"
            " ORDER BY ordinal DESC LIMIT 1"
        ).fetchone()
    assert row["data_type"] == "string"
    assert row["ordinal"] == 8  # appended after the seven seeded columns


def test_duplicate_column_name_is_rejected_inline(signed_in):
    client, token = signed_in
    response = client.post(
        "/datasets/customer-orders/columns",
        data={"_csrf": token, "name": "order_id", "data_type": "integer"},
    )
    assert response.status_code == 400
    assert "already exists on this dataset" in response.text
    with connect() as conn:
        count = conn.execute(
            "SELECT COUNT(*) FROM dataset_columns WHERE dataset_id"
            " = (SELECT id FROM datasets WHERE slug = 'customer-orders')"
        ).fetchone()[0]
    assert count == 7


def test_invalid_data_type_is_rejected(signed_in):
    client, token = signed_in
    response = client.post(
        "/datasets/customer-orders/columns",
        data={"_csrf": token, "name": "mystery", "data_type": "geography"},
    )
    assert response.status_code == 400
    assert "supported column types" in response.text


def test_deleting_a_middle_column_renumbers_the_rest(signed_in):
    client, token = signed_in
    with connect() as conn:
        dataset_id = conn.execute(
            "SELECT id FROM datasets WHERE slug = 'customer-orders'"
        ).fetchone()[0]
        middle = conn.execute(
            "SELECT id, name FROM dataset_columns WHERE dataset_id = ? AND ordinal = 3",
            (dataset_id,),
        ).fetchone()
    response = client.post(
        f"/datasets/customer-orders/columns/{middle['id']}/delete",
        data={"_csrf": token},
        follow_redirects=False,
    )
    assert response.status_code == 303
    with connect() as conn:
        ordinals = [
            row["ordinal"]
            for row in conn.execute(
                "SELECT ordinal FROM dataset_columns WHERE dataset_id = ? ORDER BY ordinal",
                (dataset_id,),
            )
        ]
    assert ordinals == [1, 2, 3, 4, 5, 6]
    assert middle["name"] not in client.get("/datasets/customer-orders").text


def test_non_owner_sees_no_column_controls(client):
    login(client, "priya.raman@metashelf.dev", "demo1234")
    html = client.get("/datasets/customer-orders").text
    assert "Add a column" not in html
    with connect() as conn:
        column_id = conn.execute(
            "SELECT id FROM dataset_columns WHERE dataset_id"
            " = (SELECT id FROM datasets WHERE slug = 'customer-orders') LIMIT 1"
        ).fetchone()[0]
    token = csrf_token(client, "/datasets/billing-invoices/edit")
    response = client.post(
        f"/datasets/customer-orders/columns/{column_id}/delete", data={"_csrf": token}
    )
    assert response.status_code == 403


def test_attach_existing_tag_and_filter_the_catalog(signed_in):
    client, token = signed_in
    with connect() as conn:
        tag_id = conn.execute("SELECT id FROM tags WHERE name = 'product'").fetchone()[0]
    response = client.post(
        "/datasets/customer-orders/tags",
        data={"_csrf": token, "tag_id": str(tag_id)},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert "#product" in client.get("/datasets/customer-orders").text

    filtered = client.get("/catalog?tag=product").text
    assert "customer-orders" in filtered and "product-catalog" in filtered

    detached = client.post(
        f"/datasets/customer-orders/tags/{tag_id}/delete",
        data={"_csrf": token},
        follow_redirects=False,
    )
    assert detached.status_code == 303
    assert "#product" not in client.get("/datasets/customer-orders").text


def test_inline_tag_creation_reuses_the_existing_tag(signed_in):
    client, token = signed_in
    for _ in range(2):
        client.post(
            "/datasets/customer-orders/tags",
            data={"_csrf": token, "new_tag": "experiments"},
            follow_redirects=False,
        )
    with connect() as conn:
        rows = conn.execute(
            "SELECT COUNT(*) FROM tags WHERE name = 'experiments'"
        ).fetchone()[0]
    assert rows == 1
    assert "#experiments" in client.get("/datasets/customer-orders").text


def test_glossary_creation_and_case_insensitive_duplicate(signed_in):
    client, token = signed_in
    created = client.post(
        "/glossary",
        data={
            "_csrf": token,
            "term": "Retention Cohort",
            "definition": "Customers grouped by the month of their first paid order.",
        },
        follow_redirects=False,
    )
    assert created.status_code == 303
    html = client.get("/glossary").text
    assert "Retention Cohort" in html
    assert "Cenius Demo" in html  # created by credited

    duplicate = client.post(
        "/glossary",
        data={
            "_csrf": token,
            "term": "retention cohort",
            "definition": "A duplicate definition that must not be stored.",
        },
    )
    assert duplicate.status_code == 400
    assert "That term already exists" in duplicate.text
    assert "A duplicate definition that must not be stored." in duplicate.text


def test_attach_glossary_term_and_see_it_on_the_glossary_page(signed_in):
    client, token = signed_in
    response = client.post(
        "/datasets/customer-orders/terms",
        data={"_csrf": token, "term": "Churn"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    detail = client.get("/datasets/customer-orders").text
    assert "Churn" in detail

    glossary = client.get("/glossary").text
    # the term card lists Customer Orders as a dataset using the term
    churn_index = glossary.index("Churn")
    assert "Customer Orders" in glossary[churn_index : churn_index + 1200]

    with connect() as conn:
        term_id = conn.execute(
            "SELECT id FROM glossary_terms WHERE term = 'Churn'"
        ).fetchone()[0]
    detached = client.post(
        f"/datasets/customer-orders/terms/{term_id}/delete",
        data={"_csrf": token},
        follow_redirects=False,
    )
    assert detached.status_code == 303
    assert "term-detached" in detached.headers["location"]


def test_unknown_glossary_term_is_rejected_inline(signed_in):
    client, token = signed_in
    response = client.post(
        "/datasets/customer-orders/terms", data={"_csrf": token, "term": "Not A Term"}
    )
    assert response.status_code == 400
    assert "create missing terms on the Glossary page" in response.text
