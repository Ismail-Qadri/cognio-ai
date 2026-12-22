"""Prove that a hosted PostgreSQL database works with Cognio AI.

Run from apps/api:  uv run python -m scripts.check_database
The address is hidden while you paste it, and it is not saved anywhere.
"""

import asyncio
import sys
from getpass import getpass

from sqlalchemy import delete
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import Settings
from app.usage.limiter import UsageLimiter, daily_usage

TEST_EMAIL = "database-check@example.invalid"


async def check(url: str) -> None:
    limiter = UsageLimiter(url, limit=2)
    engine = create_async_engine(url)
    try:
        await limiter.create_table()
        print("Connected, and the daily_usage table is ready.")

        results = [await limiter.take(TEST_EMAIL) is not None for _ in range(3)]
        if results != [True, True, False]:
            raise SystemExit(f"FAILED: the daily limit gave {results}.")
        print("The daily limit works: 2 messages allowed, the third refused.")
    finally:
        async with engine.begin() as connection:
            await connection.execute(delete(daily_usage).where(daily_usage.c.email == TEST_EMAIL))
        await engine.dispose()
        await limiter.close()
    print("Test data removed. Your database is ready for Cognio AI.")


def main() -> None:
    address = getpass("Paste your Neon address, then press Enter (it stays hidden): ").strip()
    if not address.startswith(("postgres://", "postgresql://")):
        raise SystemExit('That is not a database address. It should start with "postgresql://".')
    url = Settings(_env_file=None, database_url=address).database_url

    # On Windows, the PostgreSQL driver does not support the default event loop.
    loop = asyncio.SelectorEventLoop if sys.platform == "win32" else None
    try:
        asyncio.run(check(url), loop_factory=loop)
    except (SQLAlchemyError, OSError) as error:
        # Show only the kind of error, because the full text can include the address.
        raise SystemExit(f"FAILED: could not use the database ({type(error).__name__}).") from None


if __name__ == "__main__":
    main()
