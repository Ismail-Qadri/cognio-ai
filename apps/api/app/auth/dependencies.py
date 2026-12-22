from typing import Annotated

from fastapi import Cookie, Depends, HTTPException

from app.auth.tokens import InvalidToken, User, read_session
from app.core.config import Settings, get_settings

SESSION_COOKIE = "cognio_session"


def get_session_secret(settings: Annotated[Settings, Depends(get_settings)]) -> str:
    secret = settings.session_secret.get_secret_value()
    if len(secret) < 32 or not settings.google_client_id:
        raise HTTPException(503, "Sign-in is not configured.")
    return secret


def get_current_user(
    settings: Annotated[Settings, Depends(get_settings)],
    secret: Annotated[str, Depends(get_session_secret)],
    cognio_session: Annotated[str | None, Cookie()] = None,
) -> User:
    try:
        user = read_session(cognio_session or "", secret)
    except InvalidToken as error:
        raise HTTPException(401, "Please sign in.") from error
    # Checked on every request, so removing someone from the list works at once.
    if not settings.is_allowed(user.email):
        raise HTTPException(401, "Please sign in.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
