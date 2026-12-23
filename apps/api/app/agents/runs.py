from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import Column, DateTime, String, Table, Uuid, delete, insert, select, update
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.database import metadata

KEEP_PAUSED_RUNS = timedelta(days=7)

agent_runs = Table(
    "agent_runs",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("email", String, nullable=False, index=True),
    Column("status", String, nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
)


class RunStore:
    """Remembers who owns each run, and whether it is waiting for a decision."""

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def start(self, email: str) -> UUID:
        run_id = uuid4()
        values = {
            "id": run_id,
            "email": email,
            "status": "running",
            "updated_at": datetime.now(UTC),
        }
        async with self._engine.begin() as connection:
            await connection.execute(insert(agent_runs), values)
        return run_id

    async def pause(self, run_id: UUID) -> None:
        async with self._engine.begin() as connection:
            await connection.execute(
                update(agent_runs)
                .where(agent_runs.c.id == run_id)
                .values(status="paused", updated_at=datetime.now(UTC))
            )

    async def claim(self, run_id: UUID, email: str) -> bool:
        """Take a paused run. Checking and changing in one statement means that a double click,
        or two open tabs, can't approve the same action twice."""
        async with self._engine.begin() as connection:
            result = await connection.execute(
                update(agent_runs)
                .where(
                    agent_runs.c.id == run_id,
                    agent_runs.c.email == email,
                    agent_runs.c.status == "paused",
                )
                .values(status="running", updated_at=datetime.now(UTC))
            )
        return result.rowcount == 1

    async def finish(self, run_id: UUID) -> None:
        async with self._engine.begin() as connection:
            await connection.execute(delete(agent_runs).where(agent_runs.c.id == run_id))

    async def expired(self, email: str) -> list[UUID]:
        query = select(agent_runs.c.id).where(
            agent_runs.c.email == email,
            agent_runs.c.updated_at < datetime.now(UTC) - KEEP_PAUSED_RUNS,
        )
        async with self._engine.connect() as connection:
            return list((await connection.execute(query)).scalars())
