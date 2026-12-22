from typing import Annotated

from fastapi import Depends, Request

from app.usage.limiter import UsageLimiter


def get_usage_limiter(request: Request) -> UsageLimiter:
    return request.app.state.usage_limiter


Limiter = Annotated[UsageLimiter, Depends(get_usage_limiter)]
