import asyncio
import json
from datetime import UTC, datetime

import httpx2
import pytest
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import BaseModel

from app.agents import graph
from app.agents.calculator import calculate, calculator
from app.agents.graph import AgentContext, Step, build_agent, first_state, run_agent
from app.agents.tools import Tool, ToolError
from app.agents.weather import WeatherInput, weather_tool
from app.ai.gateway import ChatMessage, ModelError, StreamEnd, TextDelta, ToolCall, TurnEnd, Usage
from app.ai.gemini import GeminiGateway
from app.api.agent import today
from app.api.chat import get_gateway
from app.documents.dependencies import get_embedder
from tests.fakes import FakeEmbedder, make_pdf

QUESTION = [ChatMessage(role="user", content="hi")]
CHECKING = Step(id="check", label="Check the answer against the results", status="running")
CHECKED = CHECKING.model_copy(update={"status": "done", "detail": "No mistakes were found."})
CHECK = ["step", "step"]  # The events that every answer with tool results ends with.


def call(name: str, call_id: str = "1", **arguments) -> ToolCall:
    return ToolCall(id=call_id, name=name, arguments=arguments)


class ScriptedGateway:
    """Plays a prepared list of turns. Each one is some text, or a list of tool calls."""

    def __init__(self, *turns: str | list[ToolCall] | ModelError) -> None:
        self.turns = list(turns)
        self.usage = Usage(calls=2, input_tokens=900, output_tokens=100)
        self.tools_offered: list[list[str]] = []
        self.results: list[dict] = []
        self.report: list[str] | ModelError = []  # What the checking agent says.
        self.checked: list[str] = []

    def start_history(self, messages):
        return [message.model_dump() for message in messages]

    def tool_result(self, tool_call, result):
        self.results.append(result)
        return {"call_id": tool_call.id, "result": result}

    async def stream_turn(self, history, tools, instructions):
        if [tool.name for tool in tools] == ["report_check"]:
            self.checked.append(history[0]["content"])
            if isinstance(self.report, ModelError):
                raise self.report
            report = call("report_check", problems=self.report)
            yield TurnEnd(history=[], calls=[report], truncated=False)
            return
        self.tools_offered.append([tool.name for tool in tools])
        self.instructions = instructions
        turn = self.turns.pop(0) if len(self.turns) > 1 else self.turns[0]
        if isinstance(turn, ModelError):
            raise turn
        if isinstance(turn, str):
            yield TextDelta(text=turn)
            yield TurnEnd(history=[], calls=[], truncated=False)
        else:
            yield TurnEnd(history=[{"calls": len(turn)}], calls=turn, truncated=False)


def run(gateway, tools=(calculator,)) -> list:
    async def collect():
        agent = build_agent(InMemorySaver())
        context = AgentContext(gateway, list(tools))
        start = first_state(gateway, QUESTION, "")
        return [part async for part in run_agent(agent, "run", context, start)]

    return asyncio.run(collect())


# The graph


def test_uses_a_tool_then_answers():
    gateway = ScriptedGateway([call("calculate", expression="6 * 7")], "It is 42.")

    assert run(gateway) == [
        Step(id="1", label="Calculate 6 * 7", status="running"),
        Step(id="1", label="Calculate 6 * 7", status="done", detail="42"),
        TextDelta(text="It is 42."),
        CHECKING,
        CHECKED,
        StreamEnd(truncated=False),
    ]
    assert gateway.results == [{"result": "42"}]


def test_a_model_that_never_stops_is_stopped():
    class Restless(ScriptedGateway):
        async def stream_turn(self, history, tools, instructions):
            self.turns = [[call("calculate", expression=str(len(history)))] if tools else "Done."]
            async for part in super().stream_turn(history, tools, instructions):
                yield part

    gateway = Restless("")
    parts = run(gateway)

    assert len(gateway.tools_offered) == graph.MAX_TURNS
    assert gateway.tools_offered[-1] == []  # The last turn can only answer.
    assert parts[-4:] == [TextDelta(text="Done."), CHECKING, CHECKED, StreamEnd(truncated=False)]


def test_running_out_of_time_forces_an_answer(monkeypatch):
    monkeypatch.setattr(graph, "MAX_SECONDS", -1)
    gateway = ScriptedGateway("Quick answer.")
    run(gateway)

    assert gateway.tools_offered == [[]]


def test_repeated_work_is_not_done_twice():
    same = {"expression": "1 + 1"}
    gateway = ScriptedGateway(
        [call("calculate", "1", **same)], [call("calculate", "2", **same)], "2"
    )
    run(gateway)

    assert "already did this" in gateway.results[1]["error"]


def test_a_failed_tool_can_be_tried_again_but_only_once():
    attempts = []

    async def fails():
        attempts.append(1)
        raise ToolError("Busy.")

    turns = [[call("test", str(number))] for number in range(3)]
    gateway = ScriptedGateway(*turns, "I couldn't check that.")
    run(gateway, [tool_that(fails)])

    assert len(attempts) == 2
    assert "failed twice" in gateway.results[2]["error"]


def test_too_many_calls_still_all_get_a_result():
    calls = [call("calculate", str(n), expression=f"{n} + 1") for n in range(8)]
    gateway = ScriptedGateway(calls, "ok")
    run(gateway)

    assert len(gateway.results) == 8
    assert sum("error" in result for result in gateway.results) == 8 - graph.MAX_CALLS_PER_TURN


class Nothing(BaseModel):
    pass


def tool_that(behaviour) -> Tool:
    async def execute(request):
        return await behaviour()

    return Tool("test", "A test tool.", Nothing, execute, lambda request: "Test")


async def refuses():
    raise ToolError("Not today.")


async def crashes():
    raise RuntimeError("secret database password")


async def hangs():
    await asyncio.sleep(10)


@pytest.mark.parametrize(
    ("behaviour", "message"),
    [
        (refuses, "Not today."),
        (crashes, "This tool isn't working right now."),
        (hangs, "This tool took too long."),
    ],
)
def test_broken_tools_do_not_break_the_agent(behaviour, message, monkeypatch):
    monkeypatch.setattr(graph, "TOOL_SECONDS", 0.05)
    gateway = ScriptedGateway([call("test")], "I couldn't check that.")
    parts = run(gateway, [tool_that(behaviour)])

    assert parts[1].status == "failed"
    assert gateway.results == [{"error": message}]
    assert parts[-1] == StreamEnd(truncated=False)


@pytest.mark.parametrize(
    ("bad_call", "message"),
    [(call("delete_everything"), "doesn't exist"), (call("calculate"), "Wrong input")],
)
def test_the_model_can_only_use_real_tools_with_valid_input(bad_call, message):
    gateway = ScriptedGateway([bad_call], "ok")
    run(gateway)

    assert message in gateway.results[0]["error"]


# The tools


@pytest.mark.parametrize(
    ("expression", "result"),
    [
        ("2480 * 0.175", "434"),
        ("0.1 + 0.2", "0.3"),
        ("-3 ** 2", "-9"),
        ("round(10 / 3, 2)", "3.33"),
    ],
)
def test_calculator(expression, result):
    assert calculate(expression) == result


@pytest.mark.parametrize(
    "expression",
    [
        "__import__('os').system('dir')",
        "open('.env').read()",
        "(1).__class__",
        "9 ** 9 ** 9",
        "'a' * 999999999",
        "1 / 0",
        "(-8) ** 0.5",
        "17.5% of 2480",
        "",
    ],
)
def test_calculator_refuses_code_and_impossible_sums(expression):
    with pytest.raises(ToolError):
        calculate(expression)


def weather(handler) -> str:
    async def ask():
        async with httpx2.AsyncClient(transport=httpx2.MockTransport(handler)) as client:
            return await weather_tool(client).run(WeatherInput(city="Pune"))

    return asyncio.run(ask())


def test_weather_is_readable():
    def handler(request):
        if "geocoding" in request.url.host:
            place = {"name": "Pune", "country": "India", "latitude": 18.5, "longitude": 73.9}
            return httpx2.Response(200, json={"results": [place]})
        forecast = {
            "current": {"time": "2026-12-23T06:00", "temperature_2m": 17.6, "weather_code": 0},
            "daily": {
                "time": ["2026-12-23"],
                "weather_code": [61],
                "temperature_2m_max": [31.6],
                "temperature_2m_min": [17.2],
                "precipitation_probability_max": [80],
            },
        }
        return httpx2.Response(200, json=forecast)

    report = weather(handler)
    assert "Pune, India" in report
    assert "17.6 °C, clear" in report
    assert "17.2 to 31.6 °C, rain, 80% chance of rain" in report


def test_weather_retries_and_uses_the_country_to_choose_a_place():
    asked = []

    def handler(request):
        asked.append(request)
        if len(asked) == 1:
            raise httpx2.ReadTimeout("slow")
        places = [
            {"name": "Hyderabad", "country": "India", "latitude": 17.4, "longitude": 78.5},
            {"name": "Hyderabad", "country": "Pakistan", "latitude": 25.4, "longitude": 68.4},
        ]
        if "geocoding" in request.url.host:
            return httpx2.Response(200, json={"results": places})
        return httpx2.Response(500)

    async def ask_weather():
        async with httpx2.AsyncClient(transport=httpx2.MockTransport(handler)) as client:
            await weather_tool(client).run(WeatherInput(city="Hyderabad, Pakistan"))

    with pytest.raises(ToolError):
        asyncio.run(ask_weather())
    assert asked[1].url.params["name"] == "Hyderabad"
    assert asked[2].url.params["latitude"] == "25.4"


@pytest.mark.parametrize(
    ("response", "message"),
    [
        (httpx2.Response(200, json={}), "No place called"),
        (httpx2.Response(500), "isn't responding"),
    ],
)
def test_weather_problems_are_explained(response, message):
    with pytest.raises(ToolError, match=message):
        weather(lambda request: response)


# Gemini's format


def test_gemini_turn_keeps_the_signature_and_joins_split_arguments():
    events = [
        {"event_type": "step.start", "index": 0, "step": {"type": "thought"}},
        {
            "event_type": "step.delta",
            "index": 0,
            "delta": {"type": "thought_signature", "signature": "abc"},
        },
        {
            "event_type": "step.start",
            "index": 1,
            "step": {"type": "function_call", "id": "7", "name": "calculate", "arguments": {}},
        },
        *(
            {
                "event_type": "step.delta",
                "index": 1,
                "delta": {"type": "arguments_delta", "arguments": piece},
            }
            for piece in ('{"expression":', '"1+1"}')
        ),
        {"event_type": "interaction.completed", "interaction": {"status": "requires_action"}},
    ]
    body = "".join(f"data: {json.dumps(event)}\n\n" for event in events)

    async def turn():
        transport = httpx2.MockTransport(lambda request: httpx2.Response(200, text=body))
        async with httpx2.AsyncClient(transport=transport) as client:
            gateway = GeminiGateway(client, "key", "model")
            return [part async for part in gateway.stream_turn([], [calculator.spec()], "")]

    end = asyncio.run(turn())[-1]
    assert end.calls == [call("calculate", "7", expression="1+1")]
    assert end.history[0] == {"type": "thought", "signature": "abc"}
    assert end.history[1]["arguments"] == {"expression": "1+1"}


# The API


def events_from(response) -> list[tuple[str, dict]]:
    lines = (block.split("\n") for block in response.text.strip().split("\n\n"))
    return [(name.removeprefix("event: "), json.loads(data[6:])) for name, data in lines]


@pytest.fixture
def client_for(make_client):
    def make(gateway, email="zed@example.com"):
        overrides = {get_gateway: lambda: gateway, get_embedder: FakeEmbedder}
        return make_client(email, overrides)

    return make


def ask(client):
    return client.post("/api/v1/agent/stream", json={"messages": [QUESTION[0].model_dump()]})


def test_agent_searches_only_your_documents_and_shows_sources(client_for):
    gateway = ScriptedGateway([call("search_documents", query="paid leave")], "24 days [1].")
    client = client_for(gateway)
    pdf = make_pdf("Staff get 24 days of paid leave.")
    client.post("/api/v1/documents", files={"file": ("handbook.pdf", pdf)})
    events = events_from(ask(client))

    assert [name for name, _ in events] == ["step", "sources", "step", "delta", *CHECK, "done"]
    assert events[1][1]["sources"][0]["page"] == 1
    assert events[2][1]["detail"] == "handbook.pdf, page 1"

    other = ScriptedGateway("Hello")
    ask(client_for(other, "amy@example.com"))
    assert "search_documents" not in other.tools_offered[0]


def test_agent_can_read_a_whole_document_but_only_its_owners(client_for):
    lines = "\n\n".join(f"Phase {number}: " + "details " * 60 for number in range(12))
    reading = [call("read_document", document="PLAN.txt")]
    gateway = ScriptedGateway(reading, "12 phases.")
    client = client_for(gateway)
    client.post("/api/v1/documents", files={"file": ("plan.txt", lines.encode())})
    ask(client)

    text = gateway.results[0]["result"]
    assert [text.count(f"Phase {number}:") for number in range(12)] == [1] * 12
    assert "plan.txt" in gateway.instructions

    amy = client_for(ScriptedGateway("ok"), "amy@example.com")
    amy.post("/api/v1/documents", files={"file": ("mine.txt", b"Amy's notes")})
    other = ScriptedGateway(reading, "I can't find it.")
    amy.app.dependency_overrides[get_gateway] = lambda: other
    ask(amy)
    assert other.results[0]["error"].endswith("The documents are: mine.txt")


def test_agent_needs_sign_in_and_counts_one_message(client_for):
    turns = [call("calculate", expression="1 + 1")], [call("calculate", expression="2 + 2")], "4"
    assert ask(client_for(ScriptedGateway("hi"), None)).status_code == 401

    client = client_for(ScriptedGateway(*turns))
    ask(client)
    assert client.get("/api/v1/auth/me").json()["messages_left"] == 1


def test_agent_reports_model_errors_and_gives_the_message_back(client_for):
    client = client_for(ScriptedGateway(ModelError("Busy.", 503)))

    assert events_from(ask(client)) == [("error", {"message": "Busy."})]
    assert client.get("/api/v1/auth/me").json()["messages_left"] == 2


@pytest.mark.parametrize(
    ("time_zone", "expected"),
    [
        ("Asia/Calcutta", "Thursday, 24 December 2026"),
        ("UTC", "Wednesday, 23 December 2026"),
        ("../../etc/passwd", "Wednesday, 23 December 2026"),
        ("Nowhere/Land", "Wednesday, 23 December 2026"),
    ],
)
def test_today_is_the_readers_today(time_zone, expected):
    assert expected in today(time_zone, datetime(2026, 12, 23, 18, 45, tzinfo=UTC))
