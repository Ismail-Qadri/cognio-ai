from fastapi import FastAPI

from app.api.echo import router as echo_router
from app.api.health import router as health_router
from app.core.config import get_settings


def create_app() -> FastAPI:
    app = FastAPI(title=get_settings().app_name, version="0.1.0")
    app.include_router(health_router, prefix="/api/v1")
    app.include_router(echo_router, prefix="/api/v1")
    return app


app = create_app()
