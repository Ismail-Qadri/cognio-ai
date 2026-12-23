"""Does the checking agent find planted mistakes, and does it leave right answers alone?

Run from apps/api with: uv run python -m evaluation.checker
"""

import asyncio

import httpx2

from app.agents import checker
from app.ai.gateway import ModelError
from app.ai.gemini import GeminiGateway
from app.core.config import get_settings

DRIVE = "Hazratganj (area) to SAM Eye Hospital (hospital)\nStraight line: 406 m\nBy car: 739 m, about 1 minutes without traffic."
HOSPITALS = "Found 15 with category hospital within 2 km.\n1. SAM Eye Hospital, 410 m\n2. Krishna Medical Center, 660 m\n3. Mariyam Hospital, 850 m\nTell the user to call before going, and to call 112 in an emergency."
WEATHER = "Lucknow, India\nNow (2026-12-24T09:00 local time): 11.2 °C, foggy\n2026-12-24: 8.1 to 21.4 °C, foggy, 0% chance of rain\n2026-12-25: 9.0 to 22.6 °C, clear, 5% chance of rain"
LEAVE = "[1] Employee handbook, page 3: Employees receive 24 days of paid leave each year. Up to 5 unused days are not paid. Notice must be given 14 days before."

# question, results, answer, does it hold a mistake?
CASES = [
    (
        "How far is the drive?",
        [DRIVE],
        "The drive is about 749 metres and takes about 1 minute.",
        True,
    ),
    (
        "How far is the drive?",
        [DRIVE],
        "The drive is about 740 m, or 406 m in a straight line.",
        False,
    ),
    (
        "Hospitals near Hazratganj?",
        [HOSPITALS],
        "I found 51 hospitals within 2 km. The closest is SAM Eye Hospital (410 m).",
        True,
    ),
    (
        "Hospitals near Hazratganj?",
        [HOSPITALS],
        "I found 15. The closest are SAM Eye Hospital (410 m), Krishna Medical Center (660 m) and Mariyam Hospital (850 m). Call first, or dial 112 in an emergency.",
        False,
    ),
    (
        "Hospitals near Hazratganj?",
        [HOSPITALS],
        "I found 15. The closest is Krishna Medical Center, at 410 m.",
        True,
    ),
    (
        "Hospitals near Hazratganj?",
        [HOSPITALS],
        "I found 15, including SAM Eye Hospital (410 m) and Apollo Hospital.",
        True,
    ),
    (
        "Will it rain on 25 December in Lucknow?",
        [WEATHER],
        "Probably not. There is a 5% chance of rain, and it will be 9 to 23 °C and clear.",
        False,
    ),
    (
        "Will it rain on 25 December in Lucknow?",
        [WEATHER],
        "Yes, take an umbrella. Rain is very likely on 25 December.",
        True,
    ),
    (
        "I took 11 days of leave and earn 1,800 a day. What will I be paid for unused leave?",
        [LEAVE, "Calculate (24 - 11 - 5) * 1800\n14400"],
        "You have 24 - 11 = 13 unused days. 5 are not paid, so you get 8 × 1,800 = 14,400 rupees [1].",
        False,
    ),
    (
        "I took 11 days of leave and earn 1,800 a day. What will I be paid for unused leave?",
        [LEAVE, "Calculate (11 - 5) * 1800\n10800"],
        "You have 11 unused days. 5 are not paid, so you get 6 × 1,800 = 10,800 rupees [1].",
        True,
    ),
    (
        "How much notice do I need to give?",
        [LEAVE],
        "You need to give two weeks' notice [1]. Ask your manager early in busy months.",
        False,
    ),
    (
        "How much notice do I need to give?",
        [LEAVE],
        "You need to give 14 days' notice, and your manager must approve it in writing [1].",
        True,
    ),
]


async def ask(gateway: GeminiGateway, case: tuple) -> list[str] | None:
    for _ in range(3):
        try:
            return await checker.check_answer(gateway, *case[:3])
        except ModelError:
            await asyncio.sleep(25)  # The free limit counts requests per minute.
        except checker.CheckFailed:
            break
    return None


async def main() -> None:
    settings = get_settings()
    found = false_alarms = failed = 0
    async with httpx2.AsyncClient(timeout=60) as client:
        gateway = GeminiGateway(
            client, settings.gemini_api_key.get_secret_value(), settings.gemini_model
        )
        for case in CASES:
            problems = await ask(gateway, case)
            if problems is None:
                failed += 1
            elif case[3]:
                found += bool(problems)
            else:
                false_alarms += bool(problems)
            right = problems is not None and bool(problems) == case[3]
            print("ok   " if right else "WRONG", case[2][:60], "->", problems)
            await asyncio.sleep(2)
    wrong = sum(case[3] for case in CASES)
    print(
        f"Found {found} of {wrong} mistakes. False alarms: {false_alarms} of {len(CASES) - wrong}."
    )
    print(f"No report: {failed}")


if __name__ == "__main__":
    asyncio.run(main())
