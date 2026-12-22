from datetime import UTC, date, datetime

from sqlalchemy import Column, Date, Integer, MetaData, String, Table, bindparam, select, text
from sqlalchemy.ext.asyncio import create_async_engine

metadata = MetaData()
daily_usage = Table(
    "daily_usage",
    metadata,
    Column("email", String, primary_key=True),
    Column("day", Date, primary_key=True),
    Column("messages", Integer, nullable=False),
)

# One statement checks and counts together. With two, messages sent at the same moment
# could both pass the check and go over the limit.
TAKE_ONE = text(
    """
    INSERT INTO daily_usage (email, day, messages) VALUES (:email, :day, 1)
    ON CONFLICT (email, day) DO UPDATE SET messages = daily_usage.messages + 1
    WHERE daily_usage.messages < :limit
    RETURNING messages
    """
).bindparams(bindparam("day", type_=Date))

GIVE_BACK = text(
    "UPDATE daily_usage SET messages = messages - 1 "
    "WHERE email = :email AND day = :day AND messages > 0"
).bindparams(bindparam("day", type_=Date))


def today() -> date:
    return datetime.now(UTC).date()


class UsageLimiter:
    """Counts each person's messages per day. Days change at midnight UTC."""

    def __init__(self, database_url: str, limit: int) -> None:
        self.limit = limit
        self._engine = create_async_engine(
            database_url,
            # A free database sleeps when idle, which closes old connections. Test before using one.
            pool_pre_ping=True,
        )

    async def create_table(self) -> None:
        async with self._engine.begin() as connection:
            await connection.run_sync(metadata.create_all)

    async def close(self) -> None:
        await self._engine.dispose()

    async def take(self, email: str) -> date | None:
        """Use one message. Returns the day it counts for, or None if none are left."""
        if self.limit < 1:
            return None
        day = today()
        async with self._engine.begin() as connection:
            values = {"email": email, "day": day, "limit": self.limit}
            row = (await connection.execute(TAKE_ONE, values)).first()
        return day if row else None

    async def give_back(self, email: str, day: date) -> None:
        async with self._engine.begin() as connection:
            await connection.execute(GIVE_BACK, {"email": email, "day": day})

    async def remaining(self, email: str) -> int:
        query = select(daily_usage.c.messages).where(
            daily_usage.c.email == email, daily_usage.c.day == today()
        )
        async with self._engine.connect() as connection:
            used = (await connection.execute(query)).scalar() or 0
        return max(self.limit - used, 0)
