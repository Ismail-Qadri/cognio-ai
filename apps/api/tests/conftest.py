import json
from collections.abc import Callable, Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.auth.dependencies import SESSION_COOKIE
from app.auth.tokens import User, create_session
from app.core.config import Settings, get_settings
from app.main import create_app
from tests.fakes import TESTVILLE

SECRET = "test-secret-that-is-long-enough-to-use"


@pytest.fixture
def settings(tmp_path) -> Settings:
    """Fixed settings that ignore the real .env file and use a throwaway database."""
    return Settings(
        _env_file=None,
        environment="development",
        database_url=f"sqlite+aiosqlite:///{tmp_path}/test.db",
        google_client_id="test-client-id",
        session_secret=SECRET,
        allowed_emails="Zed@example.com, amy@example.com",
        daily_messages=2,
    )


async def no_road(*_) -> None:
    return None


@pytest.fixture
def make_client(settings, monkeypatch, tmp_path) -> Iterator[Callable[..., TestClient]]:
    monkeypatch.setattr("app.main.get_settings", lambda: settings)
    (tmp_path / "places").mkdir()
    (tmp_path / "places" / "testville.json").write_text(json.dumps(TESTVILLE))
    monkeypatch.setattr("app.places.store.DATA", tmp_path / "places")
    monkeypatch.setattr("app.places.roads.RoadRouter._ask", no_road)  # Tests stay offline.
    clients = []

    def make(signed_in_as: str | None = "zed@example.com", overrides: dict | None = None):
        app: FastAPI = create_app()
        app.dependency_overrides[get_settings] = lambda: settings
        app.dependency_overrides.update(overrides or {})
        client = TestClient(app)
        client.__enter__()  # Runs the startup code, which creates the database table.
        clients.append(client)
        if signed_in_as:
            user = User(email=signed_in_as, name="Zed")
            client.cookies.set(SESSION_COOKIE, create_session(user, SECRET))
        return client

    yield make
    for client in clients:
        client.__exit__(None, None, None)
