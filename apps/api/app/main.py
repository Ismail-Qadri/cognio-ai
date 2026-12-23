from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx2
from fastapi import FastAPI

from app.activity.store import ActivityStore
from app.agents.checkpoints import open_checkpointer
from app.agents.graph import build_agent
from app.agents.runs import RunStore
from app.api.activity import router as activity_router
from app.api.agent import router as agent_router
from app.api.auth import router as auth_router
from app.api.chat import router as chat_router
from app.api.documents import router as documents_router
from app.api.echo import router as echo_router
from app.api.health import router as health_router
from app.api.notes import router as notes_router
from app.core.config import get_settings
from app.core.database import create_tables, open_database
from app.documents.store import DocumentStore
from app.notes.store import NoteStore
from app.places.roads import RoadRouter
from app.places.store import PlaceStore
from app.usage.limiter import UsageLimiter


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Open shared resources at startup and close them at shutdown."""
    settings = get_settings()
    engine = open_database(settings.database_url)
    await create_tables(engine)
    app.state.usage_limiter = UsageLimiter(engine, settings.daily_messages)
    app.state.a2a_limiter = UsageLimiter(engine, settings.a2a_daily_messages)
    app.state.document_store = DocumentStore(engine)
    app.state.note_store = NoteStore(engine)
    app.state.place_store = PlaceStore(engine)
    await app.state.place_store.load_files()
    app.state.run_store = RunStore(engine)
    app.state.activity_store = ActivityStore(engine)
    await app.state.activity_store.remove_old()
    try:
        async with (
            httpx2.AsyncClient(timeout=60) as client,
            open_checkpointer(settings.database_url) as checkpointer,
        ):
            app.state.http_client = client
            app.state.road_router = RoadRouter(client)
            app.state.agent = build_agent(checkpointer)
            yield
    finally:
        await app.state.activity_store.finish_saving()
        await engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(title=get_settings().app_name, version="0.1.0", lifespan=lifespan)
    app.include_router(health_router, prefix="/api/v1")
    app.include_router(echo_router, prefix="/api/v1")
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(agent_router, prefix="/api/v1")
    app.include_router(notes_router, prefix="/api/v1")
    app.include_router(documents_router, prefix="/api/v1")
    app.include_router(activity_router, prefix="/api/v1")
    app.include_router(chat_router, prefix="/api/v1")
    if get_settings().a2a_is_on:
        from app.partners.server import add_a2a  # Large, so it is only loaded when it is used.

        add_a2a(app, get_settings())
    return app


app = create_app()
