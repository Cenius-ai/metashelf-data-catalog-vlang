"""Authentication: sign-in, remembered target, sign-up and sign-out."""

from __future__ import annotations

from conftest import DEMO_EMAIL, DEMO_PASSWORD, csrf_token, login


def test_protected_page_redirects_to_login_with_next_target(client):
    response = client.get("/requests", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/login?next=/requests"

    login_page = client.get("/login?next=/requests")
    assert 'name="next" value="/requests"' in login_page.text

    signed_in = login(client, next_path="/requests")
    assert signed_in.headers["location"] == "/requests"
    assert client.get("/requests").status_code == 200


def test_login_without_next_target_lands_on_dashboard(client):
    response = login(client, next_path="")
    assert response.status_code == 303
    assert response.headers["location"] == "/dashboard"


def test_non_local_next_target_is_rejected(client):
    response = login(client, next_path="https://example.com/steal")
    assert response.status_code == 303
    assert response.headers["location"] == "/dashboard"


def test_wrong_password_shows_one_non_enumerating_message(client):
    response = client.post(
        "/login",
        data={"email": DEMO_EMAIL, "password": "***REDACTED-SECRET***", "next": "/dashboard"},
    )
    assert response.status_code == 401
    assert response.text.count("Email or password is incorrect.") == 1
    assert "no such user" not in response.text.lower()
    assert DEMO_EMAIL in response.text  # the e-mail is preserved for a retry


def test_unknown_email_gets_the_same_message(client):
    response = client.post(
        "/login", data={"email": "nobody@metashelf.dev", "password": DEMO_PASSWORD}
    )
    assert response.status_code == 401
    assert "Email or password is incorrect." in response.text


def test_demo_credentials_are_documented_and_accepted(client):
    login_page = client.get("/login").text
    assert "Demo: cenius@cenius.ai / cenius" in login_page

    response = login(client)
    assert response.status_code == 303
    dashboard = client.get("/dashboard")
    assert dashboard.status_code == 200
    assert "Cenius Demo" in dashboard.text


def test_password_is_stored_hashed_not_plaintext(client):
    from conftest import connect

    with connect() as conn:
        row = conn.execute(
            "SELECT password_hash FROM users WHERE email = ?", (DEMO_EMAIL,)
        ).fetchone()
    stored = row["password_hash"]
    assert stored != DEMO_PASSWORD
    assert stored.startswith("pbkdf2_sha256$")
    assert DEMO_PASSWORD not in stored


def test_signup_duplicate_email_rerenders_with_inline_message(client):
    token = csrf_token(client, "/signup")
    response = client.post(
        "/signup",
        data={
            "_csrf": token,
            "display_name": "Priya Clone",
            "email": DEMO_EMAIL.upper(),
            "password": "supersecret",
        },
    )
    assert response.status_code < 500
    assert response.status_code == 400
    assert "Email already registered" in response.text
    assert "Priya Clone" in response.text  # display name preserved


def test_signup_creates_account_and_signs_in(client):
    token = csrf_token(client, "/signup")
    response = client.post(
        "/signup",
        data={
            "_csrf": token,
            "display_name": "Nadia Haddad",
            "email": "nadia.haddad@metashelf.dev",
            "password": "a-good-password",
        },
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/dashboard"
    dashboard = client.get("/dashboard")
    assert "Nadia Haddad" in dashboard.text


def test_signup_validates_fields(client):
    token = csrf_token(client, "/signup")
    response = client.post(
        "/signup",
        data={"_csrf": token, "display_name": "N", "email": "not-an-email", "password": "short"},
    )
    assert response.status_code == 400
    assert "valid e-mail address" in response.text
    assert "at least 8 characters" in response.text


def test_sign_out_clears_the_session(signed_in):
    client, token = signed_in
    response = client.post("/logout", data={"_csrf": token}, follow_redirects=False)
    assert response.status_code == 303
    assert client.get("/dashboard", follow_redirects=False).status_code == 303
    catalog = client.get("/catalog")
    assert "Sign in" in catalog.text and "Sign up" in catalog.text


def test_csrf_token_is_required_for_writes(client):
    login(client)
    response = client.post(
        "/datasets", data={"name": "No token", "description": "Should be rejected outright."}
    )
    assert response.status_code == 403
