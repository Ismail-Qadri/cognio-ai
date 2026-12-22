from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field

from app.auth.dependencies import SESSION_COOKIE, CurrentUser, get_session_secret
from app.auth.tokens import (
    SESSION_LENGTH,
    GoogleUnavailable,
    InvalidToken,
    User,
    create_session,
    verify_google_token,
)
from app.core.config import Settings, get_settings
from app.usage.dependencies import Limiter

router = APIRouter(prefix="/auth", tags=["auth"])


class AuthConfig(BaseModel):
    google_client_id: str


class GoogleSignIn(BaseModel):
    credential: str = Field(min_length=1, max_length=4096)


class Me(BaseModel):
    email: str
    name: str
    messages_left: int
    daily_messages: int


@router.get("/config")
async def auth_config(
    settings: Annotated[Settings, Depends(get_settings)],
    _: Annotated[str, Depends(get_session_secret)],
) -> AuthConfig:
    """The client ID is public: every website with a Google button shows it."""
    return AuthConfig(google_client_id=settings.google_client_id)


# Plain "def", because checking the token can wait on the network without "await".
# FastAPI runs it in a thread, so other requests are not blocked.
@router.post("/google", status_code=204)
def sign_in(
    body: GoogleSignIn,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    secret: Annotated[str, Depends(get_session_secret)],
) -> None:
    try:
        user: User = verify_google_token(body.credential, settings.google_client_id)
    except InvalidToken as error:
        raise HTTPException(401, "Google sign-in failed. Please try again.") from error
    except GoogleUnavailable as error:
        raise HTTPException(503, "Could not reach Google. Please try again.") from error

    if not settings.is_allowed(user.email):
        raise HTTPException(403, f"{user.email} hasn't been invited to Cognio AI yet.")

    response.set_cookie(
        SESSION_COOKIE,
        create_session(user, secret),
        max_age=int(SESSION_LENGTH.total_seconds()),
        httponly=True,  # JavaScript can't read it, so injected scripts can't steal it.
        secure=settings.environment != "development",
        samesite="lax",  # Other websites can't send it with their POST requests.
    )


@router.get("/me")
async def me(user: CurrentUser, limiter: Limiter) -> Me:
    return Me(
        email=user.email,
        name=user.name,
        messages_left=await limiter.remaining(user.email),
        daily_messages=limiter.limit,
    )


@router.post("/sign-out", status_code=204)
async def sign_out(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE)
