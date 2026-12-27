"""Tests run against a throwaway database and upload folder, never your real ones."""

import os
import tempfile
from pathlib import Path

import pytest

_TMP = Path(tempfile.mkdtemp(prefix="hb-test-"))
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{(_TMP / 'test.db').as_posix()}"
os.environ["SECRET_KEY"] = "test-only-secret-key-not-used-anywhere-else"
os.environ["DEMO_PASSWORD"] = ""

from fastapi.testclient import TestClient  # noqa: E402

from app.database import engine  # noqa: E402
from app.main import app  # noqa: E402
from app.routers import documents  # noqa: E402

documents.UPLOADS_DIR = _TMP / "uploads"
documents.UPLOADS_DIR.mkdir()


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client
        # Without this the database thread keeps the test run from exiting.
        test_client.portal.call(engine.dispose)


@pytest.fixture(scope="session")
def auth(client):
    """auth("admin") returns the headers of a signed-in demo user."""
    cache: dict[str, dict[str, str]] = {}

    def headers(name: str) -> dict[str, str]:
        if name not in cache:
            email = f"{name}@healthbridge.in"
            first = client.post("/api/auth/login", json={"email": email, "password": f"{name}123"})
            second = client.post(
                "/api/auth/mfa",
                json={"email": email, "code": "123456", "mfa_token": first.json()["access_token"]},
            )
            cache[name] = {"Authorization": f"Bearer {second.json()['access_token']}"}
        return cache[name]

    return headers
