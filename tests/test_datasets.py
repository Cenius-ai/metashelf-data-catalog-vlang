"""Dataset create, edit guard (owner-or-admin), archive lifecycle and 404s."""

from __future__ import annotations

from conftest import connect, login

DESCRIPTION = "Every order placed through the storefront, one row per line item."


def test_create_dataset_redirects_to_its_detail_page(signed_in):
    client, token = signed_in
    response = client.post(
        "/datasets",
        data={"_csrf": token, "name": "Web Events", "description": DESCRIPTION},
        follow_redirects=False,
    )
    assert response.status_code == 303
    location = response.headers["location"]
    assert location.startswith("/datasets/web-events-2")

    detail = client.get("/datasets/web-events-2")
    assert detail.status_code == 200
    assert "Cenius Demo" in detail.text  # owned by the signed-in user


def test_second_dataset_with_the_same_name_gets_a_numeric_suffix(signed_in):
    client, token = signed_in
    for _ in range(2):
        client.post(
            "/datasets",
            data={"_csrf": token, "name": "Web Events", "description": DESCRIPTION},
        )
    assert client.get("/datasets/web-events-2").status_code == 200
    assert client.get("/datasets/web-events-3").status_code == 200


def test_create_form_preserves_values_and_reports_validation_errors(signed_in):
    client, token = signed_in
    response = client.post(
        "/datasets",
        data={"_csrf": token, "name": "", "description": "short"},
    )
    assert response.status_code == 400
    assert "Name is required" in response.text
    assert "short" in response.text
    assert "<500" not in response.text


def test_owner_can_edit_and_the_change_is_persisted(signed_in):
    client, token = signed_in
    response = client.post(
        "/datasets/customer-orders/edit",
        data={
            "_csrf": token,
            "name": "Customer Orders",
            "description": "One row per order line, reconciled nightly with the ledger.",
        },
        follow_redirects=False,
    )
    assert response.status_code == 303
    detail = client.get("/datasets/customer-orders")
    assert "reconciled nightly with the ledger" in detail.text


def test_non_owner_gets_the_styled_403_and_no_form(client):
    assert login(client, "priya.raman@metashelf.dev", "demo1234").status_code == 303
    response = client.get("/datasets/customer-orders/edit")
    assert response.status_code == 403
    assert "Only the dataset owner or a catalog admin" in response.text
    assert 'id="name"' not in response.text


def test_non_owner_cannot_post_an_edit(client):
    login(client, "priya.raman@metashelf.dev", "demo1234")
    from conftest import csrf_token

    token = csrf_token(client, "/datasets/billing-invoices/edit")
    response = client.post(
        "/datasets/customer-orders/edit",
        data={"_csrf": token, "name": "Hijacked", "description": "Should never be saved."},
    )
    assert response.status_code == 403
    assert "Hijacked" not in client.get("/datasets/customer-orders").text


def test_admin_can_edit_someone_elses_dataset(admin_client):
    client, token = admin_client
    form = client.get("/datasets/customer-orders/edit")
    assert form.status_code == 200
    assert "Customer Orders" in form.text  # prefilled

    response = client.post(
        "/datasets/customer-orders/edit",
        data={
            "_csrf": token,
            "name": "Customer Orders",
            "description": "Curated by the catalog admin for the Q3 data review.",
        },
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert "Curated by the catalog admin" in client.get("/datasets/customer-orders").text


def test_archive_hides_then_unarchive_restores(signed_in):
    client, token = signed_in
    archived = client.post(
        "/datasets/customer-orders/archive", data={"_csrf": token}, follow_redirects=False
    )
    assert archived.status_code == 303

    assert "customer-orders" not in client.get("/catalog").text
    detail = client.get("/datasets/customer-orders")
    assert "Archived" in detail.text

    restored = client.post(
        "/datasets/customer-orders/unarchive", data={"_csrf": token}, follow_redirects=False
    )
    assert restored.status_code == 303
    assert "customer-orders" in client.get("/catalog").text
    assert "Archived" not in client.get("/datasets/customer-orders").text


def test_non_owner_cannot_archive(client):
    login(client, "priya.raman@metashelf.dev", "demo1234")
    from conftest import csrf_token

    token = csrf_token(client, "/datasets/billing-invoices/edit")
    response = client.post("/datasets/customer-orders/archive", data={"_csrf": token})
    assert response.status_code == 403
    with connect() as conn:
        row = conn.execute(
            "SELECT archived_at FROM datasets WHERE slug = 'customer-orders'"
        ).fetchone()
    assert row["archived_at"] is None


def test_unknown_slug_renders_a_friendly_404(client):
    response = client.get("/datasets/does-not-exist")
    assert response.status_code == 404
    assert "We could not find that page" in response.text
    assert "Traceback" not in response.text


def test_new_dataset_form_requires_a_signed_in_user(client):
    response = client.get("/datasets/new", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/login?next=/datasets/new"


def test_archived_dataset_is_read_only_on_its_detail_page(signed_in):
    client, token = signed_in
    client.post("/datasets/customer-orders/archive", data={"_csrf": token}, follow_redirects=False)
    html = client.get("/datasets/customer-orders").text
    assert "archived and read-only" in html
    assert "Add a column" not in html
    assert "Edit dataset" in html  # the owner can still reach the edit form to restore it


def test_forbidden_page_is_publicly_reachable(client):
    response = client.get("/403")
    assert response.status_code == 403
    assert "Only the dataset owner or a catalog admin" in response.text
