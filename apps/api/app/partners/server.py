"""Lets other agents ask Cognio's places agent, using the Agent2Agent (A2A) protocol.

It can only use public information. It has no tools for documents, notes or accounts, so even a
stolen key can't reach them.
"""

import secrets
from uuid import uuid4

from a2a.helpers import new_text_message
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import (
    AgentCapabilities,
    AgentCard,
    AgentInterface,
    AgentSkill,
    HTTPAuthSecurityScheme,
    Role,
    SecurityRequirement,
    SecurityScheme,
    StringList,
)
from a2a.utils.errors import InternalError, InvalidParamsError, UnsupportedOperationError
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from starlette.routing import Route

from app.activity.record import Stopwatch
from app.agents.calculator import calculator
from app.agents.graph import AgentContext, AnswerReplaced, first_state, run_agent
from app.agents.map_tools import find_places, measure_distance
from app.agents.weather import weather_tool
from app.ai.gateway import AgentGateway, ChatMessage, ModelError, TextDelta
from app.ai.gemini import GeminiGateway
from app.api.agent import SAFETY, today
from app.core.config import Settings

PATH = "/api/v1/a2a"
CALLER = "a2a"  # All other agents share one daily limit under this name.
MAX_QUESTION = 2000
MAX_BODY = 20_000
INSTRUCTIONS = (
    "You answer questions from other AI agents about places, distances and weather in Lucknow, "
    "India. Use your tools for every fact, and never replace a missing result with a guess. "
    "Refuse other topics in one sentence. Answer briefly in plain text. Copy distances exactly."
)


def build_card(settings: Settings) -> AgentCard:
    """The public description that other agents read before they ask anything."""
    return AgentCard(
        name="Cognio places agent",
        description="Finds places and distances in Lucknow, India, and checks the weather. "
        "Every question stands alone, because earlier ones aren't remembered.",
        version="1.0.0",
        supported_interfaces=[
            AgentInterface(
                url=settings.public_url.rstrip("/") + PATH,
                protocol_binding="JSONRPC",
                protocol_version="1.0",
            )
        ],
        capabilities=AgentCapabilities(streaming=False, push_notifications=False),
        security_schemes={
            "key": SecurityScheme(http_auth_security_scheme=HTTPAuthSecurityScheme(scheme="Bearer"))
        },
        security_requirements=[SecurityRequirement(schemes={"key": StringList()})],
        default_input_modes=["text/plain"],
        default_output_modes=["text/plain"],
        skills=[
            AgentSkill(
                id="places",
                name="Places and distances in Lucknow",
                description="Finds hospitals, parks, cafes and more near an area or landmark, and "
                "measures distances by car and in a straight line.",
                tags=["maps", "places", "distance"],
                examples=["Which parks are within 2 km of Hazratganj?"],
            ),
            AgentSkill(
                id="weather",
                name="Weather",
                description="Gives the current weather and a 5-day forecast.",
                tags=["weather"],
                examples=["Will it rain in Lucknow tomorrow?"],
            ),
        ],
    )


class PlacesAgent(AgentExecutor):
    def __init__(self, app: FastAPI, settings: Settings) -> None:
        self._app = app  # Its connections are opened later, when the app starts.
        self._settings = settings

    def gateway(self) -> AgentGateway:
        key = self._settings.gemini_api_key
        if key is None or not key.get_secret_value():
            raise ModelError("The AI model is not configured.", 503)
        return GeminiGateway(
            self._app.state.http_client, key.get_secret_value(), self._settings.gemini_model
        )

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        question = context.get_user_input().strip()
        if not 1 <= len(question) <= MAX_QUESTION:
            raise InvalidParamsError(f"Send a text of 1 to {MAX_QUESTION} characters.")
        state = self._app.state
        day = await state.a2a_limiter.take(CALLER)
        if day is None:
            raise InternalError("The daily limit for other agents is used up. Try tomorrow.")
        watch = Stopwatch("a2a")
        try:
            answer = await self._answer(question, watch)
        except ModelError as error:
            await state.a2a_limiter.give_back(CALLER, day)
            raise InternalError(error.message) from error
        await event_queue.enqueue_event(
            new_text_message(answer, context_id=context.context_id, role=Role.ROLE_AGENT)
        )

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        raise UnsupportedOperationError("Answers come in one piece, so nothing can be cancelled.")

    async def _answer(self, question: str, watch: Stopwatch) -> str:
        state, maps, run_id = self._app.state, [], f"a2a-{uuid4()}"
        gateway = self.gateway()
        tools = [
            calculator,
            weather_tool(state.http_client),
            find_places(state.place_store, maps),
            measure_distance(state.place_store, state.road_router, maps),
        ]
        messages = [ChatMessage(role="user", content=question)]
        start = first_state(gateway, messages, f"{INSTRUCTIONS}\n{SAFETY}", today("Asia/Kolkata"))
        context = AgentContext(gateway, tools, maps=maps)
        answer = ""
        try:
            async for part in run_agent(state.agent, run_id, context, start):
                if isinstance(part, TextDelta):
                    answer += part.text
                elif isinstance(part, AnswerReplaced):
                    answer = part.text
            watch.outcome = "done"
        except ModelError as error:
            watch.failed(error.message)
            raise
        finally:
            record = watch.record(gateway.usage, context.tool_uses, context.check)
            state.activity_store.save_soon(CALLER, record)
            await state.agent.checkpointer.adelete_thread(run_id)
        if not answer:
            raise ModelError("There was no answer. Please try again.", 502)
        return answer + ("\n\nMap data © OpenStreetMap contributors" if maps else "")


def add_a2a(app: FastAPI, settings: Settings) -> None:
    card = build_card(settings)
    handler = DefaultRequestHandler(PlacesAgent(app, settings), InMemoryTaskStore(), card)
    expected = f"Bearer {settings.a2a_key.get_secret_value()}".encode()
    [route] = create_jsonrpc_routes(handler, PATH)

    async def only_with_key(request: Request) -> Response:
        # Comparing in constant time doesn't show how much of a guessed key was right.
        if not secrets.compare_digest(request.headers.get("authorization", "").encode(), expected):
            return JSONResponse(
                {"detail": "Send the key."}, 401, headers={"WWW-Authenticate": "Bearer"}
            )
        size = request.headers.get("content-length", "")
        if not size.isdigit() or int(size) > MAX_BODY:
            return JSONResponse({"detail": "The message is too long."}, 413)
        return await route.endpoint(request)

    app.router.routes.extend(create_agent_card_routes(card))  # The card is public.
    app.router.routes.append(Route(PATH, only_with_key, methods=["POST"]))
