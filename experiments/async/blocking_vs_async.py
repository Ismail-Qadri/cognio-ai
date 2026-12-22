"""Three fake 1-second LLM calls, run three ways. Predict each time before running."""

import asyncio
import time


async def good_call() -> None:
    await asyncio.sleep(1)  # hands control back to the event loop while waiting


async def bad_call() -> None:
    time.sleep(1)  # blocks the whole event loop, even inside "async def"


async def sequential() -> None:
    for _ in range(3):
        await good_call()


async def concurrent() -> None:
    await asyncio.gather(good_call(), good_call(), good_call())


async def concurrent_but_blocking() -> None:
    await asyncio.gather(bad_call(), bad_call(), bad_call())


async def main() -> None:
    for scenario in (sequential, concurrent, concurrent_but_blocking):
        start = time.perf_counter()
        await scenario()
        print(f"{scenario.__name__:<25} {time.perf_counter() - start:.2f}s")


asyncio.run(main())
