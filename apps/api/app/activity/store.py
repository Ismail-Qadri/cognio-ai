"""Remembers how each question went, but never what was asked or answered."""

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from statistics import median
from uuid import uuid4

from pydantic import BaseModel, field_validator
from sqlalchemy import (
    JSON,
    Column,
    DateTime,
    Float,
    Integer,
    String,
    Table,
    Uuid,
    delete,
    insert,
    select,
)
from sqlalchemy.ext.asyncio import AsyncEngine

from app.activity.record import Record
from app.core.database import metadata

logger = logging.getLogger(__name__)

KEEP = timedelta(days=30)
SHOWN_DAYS = 7
SHOWN_RECORDS = 20
MAX_RECORDS = 5000

activity = Table(
    "activity",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("email", String, nullable=False, index=True),
    Column("at", DateTime(timezone=True), nullable=False, index=True),
    Column("kind", String, nullable=False),
    Column("outcome", String, nullable=False),
    Column("error", String, nullable=False),
    Column("seconds", Float, nullable=False),
    Column("first_text_seconds", Float),
    Column("model_calls", Integer, nullable=False),
    Column("input_tokens", Integer, nullable=False),
    Column("output_tokens", Integer, nullable=False),
    Column("check", String, nullable=False),
    Column("tools", JSON, nullable=False),
)


class SavedRecord(Record):
    at: datetime

    @field_validator("at")
    @classmethod
    def add_time_zone(cls, at: datetime) -> datetime:
        """SQLite forgets the time zone. Without it, a browser shows the wrong hour."""
        return at if at.tzinfo else at.replace(tzinfo=UTC)


class ToolSummary(BaseModel):
    name: str
    uses: int
    failures: int
    typical_seconds: float


class Summary(BaseModel):
    questions: int
    failures: int
    corrections: int
    model_calls: int
    tokens: int
    typical_seconds: float | None  # Half of the answers were faster than this.
    slow_seconds: float | None  # 95 of 100 answers were faster than this.
    tools: list[ToolSummary]
    recent: list[SavedRecord]


def summarise(records: list[SavedRecord]) -> Summary:
    times = sorted(one.seconds for one in records if one.outcome in ("done", "waiting"))
    uses: dict[str, list] = {}
    for record in records:
        for tool in record.tools:
            uses.setdefault(tool.name, []).append(tool)
    return Summary(
        questions=sum(one.kind != "approval" for one in records),
        failures=sum(one.outcome == "failed" for one in records),
        corrections=sum(one.check == "corrected" for one in records),
        model_calls=sum(one.model_calls for one in records),
        tokens=sum(one.input_tokens + one.output_tokens for one in records),
        typical_seconds=median(times) if times else None,
        # An average hides the slow answers that annoy people, so show them separately.
        slow_seconds=times[int(0.95 * (len(times) - 1) + 0.5)] if times else None,
        tools=[
            ToolSummary(
                name=name,
                uses=len(all_uses),
                failures=sum(not one.worked for one in all_uses),
                typical_seconds=median(one.seconds for one in all_uses),
            )
            for name, all_uses in sorted(uses.items(), key=lambda item: -len(item[1]))
        ],
        recent=records[:SHOWN_RECORDS],
    )


class ActivityStore:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine
        self._saving: set[asyncio.Task] = set()

    def save_soon(self, email: str, record: Record) -> None:
        """Save in the background, so that monitoring never slows down or breaks an answer."""
        task = asyncio.create_task(self._save(email, record))
        self._saving.add(task)  # Python may drop a task that nothing refers to.
        task.add_done_callback(self._saving.discard)

    async def finish_saving(self) -> None:
        await asyncio.gather(*self._saving)

    async def _save(self, email: str, record: Record) -> None:
        values = record.model_dump() | {"id": uuid4(), "email": email, "at": datetime.now(UTC)}
        try:
            async with self._engine.begin() as connection:
                await connection.execute(insert(activity), values)
        except Exception:
            logger.exception("The activity record wasn't saved")

    async def remove_old(self) -> None:
        async with self._engine.begin() as connection:
            await connection.execute(
                delete(activity).where(activity.c.at < datetime.now(UTC) - KEEP)
            )

    async def summary(self, email: str | None) -> Summary:
        """One person's last days, or everyone's when `email` is None."""
        query = (
            select(activity)
            .where(activity.c.at >= datetime.now(UTC) - timedelta(days=SHOWN_DAYS))
            .order_by(activity.c.at.desc())
            .limit(MAX_RECORDS)
        )
        if email is not None:
            query = query.where(activity.c.email == email)
        async with self._engine.connect() as connection:
            rows = (await connection.execute(query)).mappings().all()
        return summarise([SavedRecord.model_validate(dict(row)) for row in rows])
