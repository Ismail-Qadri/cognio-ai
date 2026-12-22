from datetime import UTC, datetime, timedelta

import jwt
from pydantic import BaseModel

GOOGLE_KEYS_URL = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = ["https://accounts.google.com", "accounts.google.com"]
SESSION_LENGTH = timedelta(days=7)

# Google signs tokens with a private key and publishes the matching public keys here.
_google_keys = jwt.PyJWKClient(GOOGLE_KEYS_URL)


class User(BaseModel):
    email: str
    name: str


class InvalidToken(Exception):
    """The token is fake, expired, or meant for someone else."""


class GoogleUnavailable(Exception):
    """Google's public keys could not be fetched, so nothing can be checked."""


def verify_google_token(token: str, client_id: str) -> User:
    """Check a Google ID token. This can wait on the network, so don't call it from async code."""
    try:
        key = _google_keys.get_signing_key_from_jwt(token).key
    except jwt.PyJWKClientConnectionError as error:
        raise GoogleUnavailable from error
    except jwt.PyJWTError as error:
        raise InvalidToken from error
    return read_google_token(token, key, client_id)


def read_google_token(token: str, key: object, client_id: str) -> User:
    try:
        claims = jwt.decode(
            token,
            key,
            algorithms=["RS256"],
            audience=client_id,
            issuer=GOOGLE_ISSUERS,
            leeway=10,
            options={"require": ["exp", "iat", "aud", "iss", "sub", "email"]},
        )
    except jwt.PyJWTError as error:
        raise InvalidToken from error
    if claims.get("email_verified") is not True:
        raise InvalidToken
    return User(email=claims["email"].casefold(), name=claims.get("name") or claims["email"])


def create_session(user: User, secret: str) -> str:
    now = datetime.now(UTC)
    claims = {"sub": user.email, "name": user.name, "iat": now, "exp": now + SESSION_LENGTH}
    return jwt.encode(claims, secret, algorithm="HS256")


def read_session(token: str, secret: str) -> User:
    try:
        claims = jwt.decode(
            token, secret, algorithms=["HS256"], options={"require": ["exp", "sub", "name"]}
        )
    except jwt.PyJWTError as error:
        raise InvalidToken from error
    return User(email=claims["sub"], name=claims["name"])
