from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx2
from fastapi import FastAPI

from app.api.auth import router as auth_router
from app.api.chat import router as chat_router
from app.api.echo import router as echo_router
from app.api.health import router as health_router
from app.core.config import get_settings
from app.usage.limiter import UsageLimiter


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Open shared resources at startup and close them at shutdown."""
    settings = get_settings()
    limiter = UsageLimiter(settings.database_url, settings.daily_messages)
    await limiter.create_table()
    app.state.usage_limiter = limiter
    try:
        async with httpx2.AsyncClient(timeout=60) as client:
            app.state.http_client = client
            yield
    finally:
        await limiter.close()


def create_app() -> FastAPI:
    app = FastAPI(title=get_settings().app_name, version="0.1.0", lifespan=lifespan)
    app.include_router(health_router, prefix="/api/v1")
    app.include_router(echo_router, prefix="/api/v1")
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(chat_router, prefix="/api/v1")
    return app


app = create_app()
