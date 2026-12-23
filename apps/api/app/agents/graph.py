"""The agent as a LangGraph graph. It works like the loop from Checkpoint 08, but can pause.

model -> (no tools needed) -> check -> end
  ^  \\-> approval -> tools -\\      approval is skipped for tools that only read
  |  \\-------------> tools -|
  \\-------------------------/
"""

import asyncio
import logging
import operator
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Annotated, Literal, TypedDict

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import Command, interrupt
from pydantic import BaseModel, ValidationError

from app.activity.record import ToolUse
from app.agents.checker import MAX_EVIDENCE, CheckFailed, check_answer
from app.agents.tools import Tool, ToolError
from app.ai.gateway import (
    AgentGateway,
    ChatMessage,
    ModelError,
    StreamEnd,
    TextDelta,
    ToolCall,
    TurnEnd,
)
from app.documents.store import FoundChunk
from app.places.models import MapView

logger = logging.getLogger(__name__)

# An agent decides its own next step, so our code must decide when it has to stop.
MAX_TURNS = 6
MAX_CALLS_PER_TURN = 5
MAX_SECONDS = 60
TOOL_SECONDS = 20
CHECK_SECONDS = 20
MESSAGES_TO_CHECK = 5
REFUSED = "The user said no. Don't try this again unless they ask for it."
MAX_FAILURES = 2  # A failed request may be tried once more, because services recover.


class Step(BaseModel):
    """One use of a tool, shown to people so they can follow what the agent does."""

    id: str
    label: str
    status: Literal["running", "done", "failed"]
    detail: str = ""


class AnswerReplaced(BaseModel):
    """A corrected answer, which takes the place of everything written so far."""

    text: str


class Action(BaseModel):
    """Something the agent wants to do that needs approval."""

    label: str
    preview: str


class ApprovalNeeded(BaseModel):
    actions: list[Action]


class AgentState(TypedDict):
    """Everything needed to continue later. It is saved, so it holds only plain data."""

    history: Annotated[list[dict], operator.add]  # New items are added, not replaced.
    instructions: str
    calls: list[dict]  # The tools the model asked for in the latest turn.
    approved: bool
    turn: int
    finished: dict[str, str]  # Results so far, to avoid repeating work.
    failures: dict[str, int]
    sources: list[dict]
    maps: list[dict]
    has_text: bool
    # Runs that were paused before these two existed don't have them.
    conversation: str
    answer: str  # What the model wrote in its latest turn.
    truncated: bool


@dataclass
class AgentContext:
    """What a run needs but must not be saved, such as connections. Built again on resume."""

    gateway: AgentGateway
    tools: list[Tool]
    sources: list[FoundChunk] = field(default_factory=list)
    maps: list[MapView] = field(default_factory=list)
    tool_uses: list[ToolUse] = field(default_factory=list)  # For monitoring.
    check: str = ""
    deadline: float = field(default_factory=lambda: time.monotonic() + MAX_SECONDS)

    def tool(self, name: str) -> Tool | None:
        return next((tool for tool in self.tools if tool.name == name), None)


def first_state(
    gateway: AgentGateway, messages: list[ChatMessage], instructions: str, today: str = ""
) -> AgentState:
    return AgentState(
        history=gateway.start_history(messages),
        instructions=f"{instructions}\n{today}",
        calls=[],
        approved=False,
        turn=0,
        finished={},
        failures={},
        sources=[],
        maps=[],
        has_text=False,
        conversation="\n\n".join(
            [today, *(f"{one.role}: {one.content[:4000]}" for one in messages[-MESSAGES_TO_CHECK:])]
        ),
        answer="",
        truncated=False,
    )


# The nodes. Each reads the state and returns only what it changes.


async def ask_model(state: AgentState, runtime: Runtime[AgentContext]) -> dict:
    context, write = runtime.context, get_stream_writer()
    turn = state["turn"] + 1
    # Without tools the model can only answer, so the last turn always ends the run.
    is_last = turn >= MAX_TURNS or time.monotonic() > context.deadline
    specs = [] if is_last else [tool.spec() for tool in context.tools]

    end = TurnEnd(history=[], calls=[], truncated=False)
    has_text, starts_new_text, answer = state["has_text"], True, ""
    async for part in context.gateway.stream_turn(state["history"], specs, state["instructions"]):
        if isinstance(part, TurnEnd):
            end = part
            continue
        if starts_new_text and has_text:
            write(TextDelta(text="\n\n"))
        starts_new_text, has_text = False, True
        answer += part.text
        write(part)

    return {
        "history": end.history,
        "calls": [] if is_last else [call.model_dump() for call in end.calls],
        "turn": turn,
        "has_text": has_text,
        "answer": answer,
        "truncated": end.truncated,
    }


async def ask_for_approval(state: AgentState, runtime: Runtime[AgentContext]) -> dict:
    # On resume this function runs again from its first line, so it must not change anything
    # before interrupt(). The first time, interrupt() pauses. The second time, it returns.
    decision = interrupt([action.model_dump() for action in _actions(state, runtime.context)])
    return {"approved": decision["approved"]}


async def use_tools(state: AgentState, runtime: Runtime[AgentContext]) -> dict:
    context, write = runtime.context, get_stream_writer()
    calls = [ToolCall.model_validate(call) for call in state["calls"]]
    allowed, extra = calls[:MAX_CALLS_PER_TURN], calls[MAX_CALLS_PER_TURN:]
    finished, failures = dict(state["finished"]), dict(state["failures"])

    steps = [Step(id=call.id, label=_label(context, call), status="running") for call in allowed]
    for step in steps:
        write(step)
    results = await asyncio.gather(
        *(_timed(context, call, finished, failures, state["approved"]) for call in allowed)
    )

    # Every request needs a result, or the provider refuses the next turn.
    history = []
    for call, step, (worked, output) in zip(allowed, steps, results, strict=True):
        if worked:
            finished[_key(call)] = output
        else:
            failures[_key(call)] = failures.get(_key(call), 0) + 1
        tool = context.tool(call.name)
        shown = tool.show(output) if worked and tool else output
        if output == REFUSED:
            shown = "You said no, so nothing was changed."
        write(step.model_copy(update={"status": "done" if worked else "failed", "detail": shown}))
        history.append(context.gateway.tool_result(call, {"result" if worked else "error": output}))
    for call in extra:
        history.append(context.gateway.tool_result(call, {"error": "Too many tools at once."}))

    return {
        "history": history,
        "calls": [],
        "approved": False,  # An approval covers only the actions that were shown.
        "finished": finished,
        "failures": failures,
        "sources": [source.model_dump() for source in context.sources],
        "maps": [one.model_dump() for one in context.maps],
    }


async def review(state: AgentState, runtime: Runtime[AgentContext]) -> dict:
    """A second agent checks the answer. If it finds a mistake, the first one corrects it."""
    context, write = runtime.context, get_stream_writer()
    step = Step(id="check", label="Check the answer against the results", status="running")
    write(step)
    results = [f"{request}\n{result}" for request, result in state["finished"].items()]
    problems = []
    try:
        async with asyncio.timeout(CHECK_SECONDS):
            problems = await check_answer(
                context.gateway, state.get("conversation", ""), results, state["answer"]
            )
            if problems:
                write(AnswerReplaced(text=await _corrected(context, state, problems)))
    except (ModelError, CheckFailed, TimeoutError):
        context.check = "possible mistakes" if problems else "not checked"
        # The answer is already on the screen, so keep it, but say that it wasn't confirmed.
        if problems:
            label, detail = "Possible mistakes in this answer", _listed(problems)
        else:
            label, detail = "This answer couldn't be checked", "The checking agent didn't respond."
        write(step.model_copy(update={"status": "failed", "label": label, "detail": detail}))
        return {}
    context.check = "corrected" if problems else "no mistakes"
    detail = f"Corrected:\n{_listed(problems)}" if problems else "No mistakes were found."
    write(step.model_copy(update={"status": "done", "detail": detail}))
    return {}


def after_model(state: AgentState, runtime: Runtime[AgentContext]) -> str:
    if not state["calls"]:
        # Without tool results there is nothing to compare the answer with.
        size = sum(len(result) for result in state["finished"].values())
        can_check = 0 < size <= MAX_EVIDENCE and state.get("answer") and not state["truncated"]
        return "review" if can_check else END
    return "ask_for_approval" if _actions(state, runtime.context) else "use_tools"


def build_agent(checkpointer: BaseCheckpointSaver):
    graph = StateGraph(AgentState, context_schema=AgentContext)
    graph.add_node(ask_model)
    graph.add_node(ask_for_approval)
    graph.add_node(use_tools)
    graph.add_node(review)
    graph.add_edge(START, "ask_model")
    graph.add_conditional_edges(
        "ask_model", after_model, ["ask_for_approval", "use_tools", "review", END]
    )
    graph.add_edge("review", END)
    graph.add_edge("ask_for_approval", "use_tools")
    graph.add_edge("use_tools", "ask_model")
    return graph.compile(checkpointer=checkpointer)


async def run_agent(
    agent, run_id: str, context: AgentContext, start: AgentState | None, approved: bool = False
) -> AsyncIterator[Step | TextDelta | AnswerReplaced | ApprovalNeeded | StreamEnd]:
    """Start a run, or continue a paused one when `start` is None."""
    truncated = False
    async for kind, part in agent.astream(
        Command(resume={"approved": approved}) if start is None else start,
        {"configurable": {"thread_id": run_id}, "recursion_limit": MAX_TURNS * 3 + 5},
        context=context,
        stream_mode=["custom", "updates"],
        durability="exit",  # Save only when a run pauses or ends, not after every node.
    ):
        if kind == "custom":
            yield part
        elif "__interrupt__" in part:
            actions = part["__interrupt__"][0].value
            yield ApprovalNeeded(actions=[Action.model_validate(one) for one in actions])
            return
        elif "ask_model" in part:
            truncated = part["ask_model"]["truncated"]
    yield StreamEnd(truncated=truncated)


# Helpers


def _listed(problems: list[str]) -> str:
    return "\n".join(f"- {problem}" for problem in problems)


async def _corrected(context: AgentContext, state: AgentState, problems: list[str]) -> str:
    request = (
        "A reviewer compared your last answer with the tool results and reported this:\n"
        f"{_listed(problems)}\n"
        "Write the complete answer again with these mistakes corrected, and change nothing else. "
        "If a report is wrong, keep that part. Don't mention the reviewer or the correction."
    )
    history = context.gateway.start_history([ChatMessage(role="user", content=request)])
    text = ""
    async for part in context.gateway.stream_turn(
        state["history"] + history, [], state["instructions"]
    ):
        if isinstance(part, TextDelta):
            text += part.text
        elif part.truncated:
            raise CheckFailed
    if not text.strip():
        raise CheckFailed
    return text


def _actions(state: AgentState, context: AgentContext) -> list[Action]:
    """The requests that need approval. Invalid ones don't, because they will not run."""
    actions = []
    for call in state["calls"][:MAX_CALLS_PER_TURN]:
        tool = context.tool(call["name"])
        if tool is None or tool.preview is None:
            continue
        try:
            request = tool.input.model_validate(call["arguments"])
        except ValidationError:
            continue
        actions.append(Action(label=tool.label(request), preview=tool.preview(request)))
    return actions


def _key(call: ToolCall) -> str:
    return f"{call.name}:{sorted(call.arguments.items())}"


def _label(context: AgentContext, call: ToolCall) -> str:
    tool = context.tool(call.name)
    if tool is None:
        return "Use a tool"
    try:
        return tool.label(tool.input.model_validate(call.arguments))
    except ValidationError:
        return "Use a tool"


async def _timed(context: AgentContext, call: ToolCall, *rest) -> tuple[bool, str]:
    started = time.monotonic()
    worked, output = await _use_tool(context, call, *rest)
    if context.tool(call.name) and output != REFUSED:  # The model can invent names.
        seconds = round(time.monotonic() - started, 2)
        context.tool_uses.append(ToolUse(name=call.name, seconds=seconds, worked=worked))
    return worked, output


async def _use_tool(
    context: AgentContext,
    call: ToolCall,
    finished: dict[str, str],
    failures: dict[str, int],
    approved: bool,
) -> tuple[bool, str]:
    """Run one tool. Problems become text for the model, so it can correct itself."""
    if _key(call) in finished:
        return False, f"You already did this. The result was: {finished[_key(call)]}"
    if failures.get(_key(call), 0) >= MAX_FAILURES:
        return False, "This has failed twice, so don't try it again."

    tool = context.tool(call.name)
    if tool is None:
        return False, "This tool doesn't exist."
    try:
        # The model writes the arguments, so check them like any other untrusted input.
        request = tool.input.model_validate(call.arguments)
        # The rule is enforced here, where the tool runs, and not only in the graph's route.
        if tool.preview and not approved:
            return False, REFUSED
        async with asyncio.timeout(TOOL_SECONDS):
            return True, await tool.run(request)
    except ValidationError as error:
        problems = "; ".join(
            f"{'.'.join(str(part) for part in one['loc'])}: {one['msg']}" for one in error.errors()
        )
        return False, f"Wrong input. {problems}"
    except ToolError as error:
        return False, str(error)
    except TimeoutError:
        return False, "This tool took too long."
    except Exception:
        logger.exception("The tool %s failed", call.name)
        return False, "This tool isn't working right now."
