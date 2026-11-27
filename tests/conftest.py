"""Shared pytest fixtures: a fresh seeded database and a sign-in helper."""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

CSRF_PATTERN = re.compile(r'name="_csrf" value="([^"]+)"')

# Seeded demo logins for the test suite: environment lookups with the
# documented development defaults (never production credentials).
DEMO_EMAIL = os.environ.get("METASHELF_DEMO_EMAIL", "cenius@cenius.ai")
DEMO_PASSWORD = os.environ.get("METASHELF_DEMO_PASSWORD", "cenius")
ADMIN_EMAIL = os.environ.get("METASHELF_ADMIN_EMAIL", "admin@metashelf.dev")
ADMIN_PASSWORD = os.environ.get("METASHELF_ADMIN_PASSWORD", "metashelf-admin")


@pytest.fixture(autouse=True, scope="session")
def fast_password_hashing():
    """Keep the real PBKDF2 code path but with a cheap iteration count in tests."""
    from app import security

    original = security.PBKDF2_ITERATIONS
    security.PBKDF2_ITERATIONS = 1_000
    yield
    security.PBKDF2_ITERATIONS = original


@pytest.fixture()
def db_path(tmp_path, monkeypatch):
    path = tmp_path / "metashelf-test.db"
    monkeypatch.setenv("METASHELF_DB", str(path))
    return path


@pytest.fixture()
def client(db_path):
    from starlette.testclient import TestClient

    from app.main import app

    with TestClient(app) as test_client:
        yield test_client


def extract_csrf(html: str) -> str:
    match = CSRF_PATTERN.search(html)
    assert match, "expected a CSRF token in the rendered form"
    return match.group(1)


def csrf_token(client, path: str = "/catalog") -> str:
    response = client.get(path)
    assert response.status_code == 200, f"GET {path} -> {response.status_code}"
    return extract_csrf(response.text)


def login(client, email: str = DEMO_EMAIL, password: str = DEMO_PASSWORD, next_path: str = "/dashboard"):
    return client.post(
        "/login",
        data={"email": email, "password": password, "next": next_path},
        follow_redirects=False,
    )


@pytest.fixture()
def signed_in(client):
    response = login(client)
    assert response.status_code == 303, response.text
    token = csrf_token(client, "/datasets/new")
    return client, token


@pytest.fixture()
def admin_client(db_path):
    from starlette.testclient import TestClient

    from app.main import app

    with TestClient(app) as test_client:
        response = login(test_client, ADMIN_EMAIL, ADMIN_PASSWORD)
        assert response.status_code == 303, response.text
        yield test_client, csrf_token(test_client, "/datasets/new")


def connect():
    """Open a transaction against the test database for direct assertions."""
    from app import db

    return db.transaction()
