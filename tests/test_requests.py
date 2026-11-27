"""Ownership request flow: create, duplicate guard, approve, reject, guard."""

from __future__ import annotations

from conftest import csrf_token, login
from conftest import connect


def request_id(dataset_slug: str, requester_email: str) -> int:
    with connect() as conn:
        return conn.execute(
            "SELECT r.id FROM ownership_requests r"
            " JOIN datasets d ON d.id = r.dataset_id"
            " JOIN users u ON u.id = r.requester_id"
            " WHERE d.slug = ? AND u.email = ? ORDER BY r.id DESC LIMIT 1",
            (dataset_slug, requester_email),
        ).fetchone()[0]


def test_requester_opens_a_request_and_the_nav_badge_appears(client):
    login(client, "tom.becker@metashelf.dev", "demo1234")
    token = csrf_token(client, "/catalog")
    response = client.post(
        "/datasets/customer-orders/requests",
        data={"_csrf": token, "message": "I already own the warehouse extraction for this table."},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert "request-sent" in response.headers["location"]

    with connect() as conn:
        row = conn.execute(
            "SELECT status FROM ownership_requests r JOIN datasets d ON d.id = r.dataset_id"
            " JOIN users u ON u.id = r.requester_id"
            " WHERE d.slug = 'customer-orders' AND u.email = 'tom.becker@metashelf.dev'"
        ).fetchone()
    assert row["status"] == "pending"

    # the dataset owner now sees a pending badge in the nav
    owner = login(client, "cenius@cenius.ai", "cenius")
    assert owner.status_code == 303
    html = client.get("/requests").text
    assert "Tom Becker" in html


def test_duplicate_pending_request_is_rejected_inline(client):
    login(client, "priya.raman@metashelf.dev", "demo1234")
    token = csrf_token(client, "/catalog")
    response = client.post(
        "/datasets/web-events/requests",
        data={"_csrf": token, "message": "Asking twice should not create a second row."},
    )
    assert response.status_code == 400
    assert "already pending" in response.text
    with connect() as conn:
        count = conn.execute(
            "SELECT COUNT(*) FROM ownership_requests r JOIN datasets d ON d.id = r.dataset_id"
            " JOIN users u ON u.id = r.requester_id"
            " WHERE d.slug = 'web-events' AND u.email = 'priya.raman@metashelf.dev'"
            " AND r.status = 'pending'"
        ).fetchone()[0]
    assert count == 1


def test_admin_approval_transfers_ownership(signed_in):
    client, token = signed_in  # cenius is the seeded catalog admin
    target = request_id("web-events", "priya.raman@metashelf.dev")
    response = client.post(f"/requests/{target}/approve", data={"_csrf": token}, follow_redirects=False)
    assert response.status_code == 303

    with connect() as conn:
        owner_email = conn.execute(
            "SELECT u.email FROM datasets d JOIN users u ON u.id = d.owner_id"
            " WHERE d.slug = 'web-events'"
        ).fetchone()[0]
        decision = conn.execute(
            "SELECT status, decided_at, decided_by FROM ownership_requests WHERE id = ?",
            (target,),
        ).fetchone()
    assert owner_email == "priya.raman@metashelf.dev"
    assert decision["status"] == "approved"
    assert decision["decided_at"] is not None

    # the requester gained the edit controls ...
    login(client, "priya.raman@metashelf.dev", "demo1234")
    assert client.get("/datasets/web-events/edit").status_code == 200
    # ... and an unrelated non-admin user still gets the 403 guard
    login(client, "tom.becker@metashelf.dev", "demo1234")
    assert client.get("/datasets/web-events/edit").status_code == 403


def test_owner_rejects_and_the_decision_is_stamped(client):
    login(client, "tom.becker@metashelf.dev", "demo1234")
    token = csrf_token(client, "/catalog")
    client.post(
        "/datasets/product-catalog/requests",
        data={"_csrf": token, "message": "Curious about the product master."},
        follow_redirects=False,
    )
    target = request_id("product-catalog", "tom.becker@metashelf.dev")

    # a non-owner, non-admin cannot decide it
    assert client.post(f"/requests/{target}/reject", data={"_csrf": token}).status_code == 403

    login(client, "maya.chen@metashelf.dev", "demo1234")
    owner_token = csrf_token(client, "/requests")
    rejected = client.post(
        f"/requests/{target}/reject", data={"_csrf": owner_token}, follow_redirects=False
    )
    assert rejected.status_code == 303
    with connect() as conn:
        row = conn.execute(
            "SELECT status, decided_at FROM ownership_requests WHERE id = ?", (target,)
        ).fetchone()
    assert row["status"] == "rejected"
    assert row["decided_at"] is not None


def test_admin_cannot_approve_their_own_request(signed_in):
    client, token = signed_in  # cenius is an admin and filed this request himself
    target = request_id("customer-lifetime-value", "cenius@cenius.ai")
    response = client.post(f"/requests/{target}/approve", data={"_csrf": token})
    assert response.status_code == 403
    assert "You cannot decide your own ownership request." in response.text
    with connect() as conn:
        status = conn.execute(
            "SELECT status FROM ownership_requests WHERE id = ?", (target,)
        ).fetchone()[0]
    assert status == "pending"


def test_admin_can_approve_a_request_on_a_foreign_dataset(admin_client):
    client, token = admin_client
    target = request_id("support-tickets", "tom.becker@metashelf.dev")
    response = client.post(f"/requests/{target}/approve", data={"_csrf": token}, follow_redirects=False)
    assert response.status_code == 303
    with connect() as conn:
        owner = conn.execute(
            "SELECT u.email FROM datasets d JOIN users u ON u.id = d.owner_id"
            " WHERE d.slug = 'support-tickets'"
        ).fetchone()[0]
    assert owner == "tom.becker@metashelf.dev"


def test_non_owner_cannot_decide_a_request(client):
    login(client, "tom.becker@metashelf.dev", "demo1234")
    token = csrf_token(client, "/catalog")
    target = request_id("web-events", "priya.raman@metashelf.dev")
    response = client.post(f"/requests/{target}/approve", data={"_csrf": token})
    assert response.status_code == 403
    with connect() as conn:
        status = conn.execute(
            "SELECT status FROM ownership_requests WHERE id = ?", (target,)
        ).fetchone()[0]
    assert status == "pending"


def test_requests_page_empty_state_for_a_new_user(client):
    token = csrf_token(client, "/signup")
    client.post(
        "/signup",
        data={
            "_csrf": token,
            "display_name": "Ines Costa",
            "email": "ines.costa@metashelf.dev",
            "password": "a-good-password",
        },
    )
    html = client.get("/requests").text
    assert "No ownership requests yet" in html
    assert "Browse the catalog" in html


def test_request_page_lists_incoming_and_outgoing(signed_in):
    client, _ = signed_in
    html = client.get("/requests").text
    assert "Web Events" in html          # incoming request from Priya
    assert "Priya Raman" in html
    assert "Customer Lifetime Value" in html  # cenius' own outgoing request
    assert "Pending" in html


def test_request_form_is_rendered_without_javascript(client):
    login(client, "tom.becker@metashelf.dev", "demo1234")
    html = client.get("/datasets/customer-orders").text
    assert 'action="/datasets/customer-orders/requests"' in html
    assert 'id="request-message"' in html
