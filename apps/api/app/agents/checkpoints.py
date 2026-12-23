from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool
from sqlalchemy.engine import make_url


@asynccontextmanager
async def open_checkpointer(database_url: str) -> AsyncIterator[BaseCheckpointSaver]:
    """Paused runs are saved in the same database as everything else, so they survive restarts."""
    url = make_url(database_url)
    if url.get_backend_name() == "sqlite":
        async with AsyncSqliteSaver.from_conn_string(url.database or ":memory:") as saver:
            await saver.setup()
            yield saver
        return

    address = url.set(drivername="postgresql").render_as_string(hide_password=False)
    async with AsyncConnectionPool(
        address,
        min_size=0,  # Keep no idle connections, so a free database can go to sleep.
        max_size=5,
        max_idle=60,
        check=AsyncConnectionPool.check_connection,
        # Hosted databases often share connections, which breaks prepared statements.
        kwargs={"autocommit": True, "prepare_threshold": None, "row_factory": dict_row},
        open=False,
    ) as pool:
        saver = AsyncPostgresSaver(pool)
        await saver.setup()
        yield saver
