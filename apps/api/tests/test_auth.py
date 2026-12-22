from datetime import UTC, datetime, timedelta

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from app.auth.tokens import GoogleUnavailable, InvalidToken, User, create_session, read_google_token
from tests.conftest import SECRET

GOOGLE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def google_token(key=GOOGLE_KEY, **changes) -> str:
    now = datetime.now(UTC)
    claims = {
        "iss": "https://accounts.google.com",
        "aud": "test-client-id",
        "sub": "123",
        "email": "Zed@Example.com",
        "email_verified": True,
        "name": "Zed",
        "iat": now,
        "exp": now + timedelta(hours=1),
    }
    return jwt.encode(claims | changes, key, algorithm="RS256")


def read(token: str) -> User:
    return read_google_token(token, GOOGLE_KEY.public_key(), "test-client-id")


def test_accepts_a_real_google_token():
    assert read(google_token()) == User(email="zed@example.com", name="Zed")


@pytest.mark.parametrize(
    "token",
    [
        google_token(key=OTHER_KEY),
        google_token(aud="another-app"),
        google_token(iss="https://evil.example"),
        google_token(exp=datetime.now(UTC) - timedelta(minutes=5)),
        google_token(email_verified=False),
        "not-a-token",
    ],
    ids=["wrong key", "other app", "wrong issuer", "expired", "unverified email", "garbage"],
)
def test_rejects_bad_google_tokens(token):
    with pytest.raises(InvalidToken):
        read(token)


@pytest.fixture
def google_says(monkeypatch):
    """Replace the call to Google with a chosen result."""

    def set_result(result):
        def fake(token, client_id):
            if isinstance(result, Exception):
                raise result
            return result

        monkeypatch.setattr("app.api.auth.verify_google_token", fake)

    return set_result


def sign_in(client):
    return client.post("/api/v1/auth/google", json={"credential": "token"})


def test_invited_person_can_sign_in_and_out(make_client, google_says):
    google_says(User(email="zed@example.com", name="Zed"))
    client = make_client(signed_in_as=None)

    response = sign_in(client)
    assert response.status_code == 204
    assert "HttpOnly" in response.headers["set-cookie"]
    assert client.get("/api/v1/auth/me").json() == {
        "email": "zed@example.com",
        "name": "Zed",
        "messages_left": 2,
        "daily_messages": 2,
    }

    client.post("/api/v1/auth/sign-out")
    assert client.get("/api/v1/auth/me").status_code == 401


def test_cookie_needs_https_outside_development(make_client, google_says, settings):
    settings.environment = "production"
    google_says(User(email="zed@example.com", name="Zed"))

    assert "Secure" in sign_in(make_client(signed_in_as=None)).headers["set-cookie"]


@pytest.mark.parametrize(
    ("result", "status"),
    [
        (User(email="stranger@example.com", name="S"), 403),
        (InvalidToken(), 401),
        (GoogleUnavailable(), 503),
    ],
)
def test_failed_sign_in_sets_no_cookie(make_client, google_says, result, status):
    google_says(result)
    response = sign_in(make_client(signed_in_as=None))

    assert response.status_code == status
    assert "set-cookie" not in response.headers


def test_removed_person_loses_access_at_once(make_client, settings):
    client = make_client()
    assert client.get("/api/v1/auth/me").status_code == 200

    settings.allowed_emails = "amy@example.com"
    assert client.get("/api/v1/auth/me").status_code == 401


def test_rejects_a_session_signed_with_another_secret(make_client):
    client = make_client(signed_in_as=None)
    forged = create_session(User(email="zed@example.com", name="Zed"), SECRET[::-1])
    client.cookies.set("cognio_session", forged)

    assert client.get("/api/v1/auth/me").status_code == 401


def test_empty_invite_list_lets_nobody_in(make_client, settings):
    settings.allowed_emails = ""

    assert make_client().get("/api/v1/auth/me").status_code == 401


def test_missing_secret_turns_sign_in_off(make_client, settings):
    settings.session_secret = type(settings.session_secret)("")

    assert make_client().get("/api/v1/auth/config").status_code == 503
