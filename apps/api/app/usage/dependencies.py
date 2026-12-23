from datetime import date
from typing import Annotated

from fastapi import Depends, HTTPException, Request

from app.auth.tokens import User
from app.usage.limiter import UsageLimiter


def get_usage_limiter(request: Request) -> UsageLimiter:
    return request.app.state.usage_limiter


Limiter = Annotated[UsageLimiter, Depends(get_usage_limiter)]


async def use_message(user: User, limiter: UsageLimiter) -> date:
    """Count one message, or refuse if none are left today."""
    day = await limiter.take(user.email)
    if day is None:
        raise HTTPException(
            429, f"You've used all {limiter.limit} messages for today. Come back tomorrow."
        )
    return day
