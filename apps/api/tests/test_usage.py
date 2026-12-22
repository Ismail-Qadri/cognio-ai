import asyncio
from datetime import date

from app.usage.limiter import UsageLimiter


def test_simultaneous_messages_cannot_pass_the_limit(tmp_path):
    async def run() -> tuple[int, int, int]:
        limiter = UsageLimiter(f"sqlite+aiosqlite:///{tmp_path}/test.db", limit=5)
        await limiter.create_table()
        results = await asyncio.gather(*(limiter.take("zed@example.com") for _ in range(20)))
        allowed = sum(day is not None for day in results)
        left = await limiter.remaining("zed@example.com")
        other = await limiter.remaining("amy@example.com")
        await limiter.close()
        return allowed, left, other

    assert asyncio.run(run()) == (5, 0, 5)


def test_a_new_day_starts_fresh(tmp_path, monkeypatch):
    async def run() -> list[int]:
        limiter = UsageLimiter(f"sqlite+aiosqlite:///{tmp_path}/test.db", limit=1)
        await limiter.create_table()
        left = []
        for day in (date(2026, 12, 23), date(2026, 12, 24)):
            monkeypatch.setattr("app.usage.limiter.today", lambda day=day: day)
            left.append(await limiter.remaining("zed@example.com"))
            await limiter.take("zed@example.com")
            left.append(await limiter.remaining("zed@example.com"))
        await limiter.close()
        return left

    assert asyncio.run(run()) == [1, 0, 1, 0]
