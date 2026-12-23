"""A second, separate agent. It plans a day out, and asks Cognio's places agent over A2A for facts.

The two agents share no code paths, memory or tools here: only messages. Start the backend with
COGNIO_A2A_KEY set, then run from apps/api:

    uv run python -m scripts.day_planner "Plan a calm afternoon near Hazratganj"

Add --url https://your-backend.onrender.com to ask the one that is online.
"""

import argparse
import asyncio

import httpx2
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import BaseModel, Field

from app.agents.graph import AgentContext, AnswerReplaced, Step, build_agent, first_state, run_agent
from app.agents.tools import Tool, ToolError
from app.ai.gateway import ChatMessage, ModelError, TextDelta
from app.ai.gemini import GeminiGateway
from app.api.agent import today
from app.core.config import get_settings
from app.partners.client import UnsafeAddress, ask_agent

INSTRUCTIONS = (
    "You plan short days out in Lucknow. You know no places yourself: ask the places agent for "
    "every place, distance and forecast. It remembers nothing, so each question must stand alone. "
    "Ask at most three questions. Then give a plan with "
    "times. Use only places it named, and say what you couldn't find out."
)


class Question(BaseModel):
    question: str = Field(min_length=5, max_length=500)


def places_agent(url: str, key: str) -> Tool[Question]:
    async def run(request: Question) -> str:
        try:
            _, answer = await ask_agent(url, key, request.question)
        except UnsafeAddress as error:
            raise ToolError(str(error)) from error
        except Exception as error:  # Another agent can fail in any way.
            raise ToolError(f"The places agent didn't answer: {error}") from error
        return answer

    return Tool(
        name="ask_places_agent",
        description="Ask another agent about places, distances or the weather in Lucknow.",
        input=Question,
        run=run,
        label=lambda request: f"Ask the places agent: {request.question}",
    )


async def main(wish: str, url: str) -> None:
    settings = get_settings()
    if not settings.a2a_is_on or settings.gemini_api_key is None:
        raise SystemExit("Set COGNIO_A2A_KEY and COGNIO_GEMINI_API_KEY in apps/api/.env first.")
    async with httpx2.AsyncClient(timeout=60) as client:
        gemini_key = settings.gemini_api_key.get_secret_value()
        gateway = GeminiGateway(client, gemini_key, settings.gemini_model)
        tool = places_agent(url, settings.a2a_key.get_secret_value())
        messages = [ChatMessage(role="user", content=wish)]
        start = first_state(gateway, messages, INSTRUCTIONS, today("Asia/Kolkata"))
        answer = ""
        try:
            agent = build_agent(InMemorySaver())
            async for part in run_agent(agent, "plan", AgentContext(gateway, [tool]), start):
                if isinstance(part, Step) and part.status != "running":
                    print(f"[{part.status}] {part.label}\n    {part.detail[:300]}\n")
                elif isinstance(part, TextDelta):
                    answer += part.text
                elif isinstance(part, AnswerReplaced):
                    answer = part.text
        except ModelError as error:
            raise SystemExit(error.message) from error
    print(answer)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Plan a day out with the help of another agent.")
    parser.add_argument("wish")
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    arguments = parser.parse_args()
    asyncio.run(main(arguments.wish, arguments.url))
