"""The agent loop: think, act, look at the result, and repeat until there is an answer."""

import asyncio
import logging
import time
from collections import Counter
from collections.abc import AsyncIterator
from typing import Literal

from pydantic import BaseModel, ValidationError

from app.agents.tools import Tool, ToolError
from app.ai.gateway import AgentGateway, ChatMessage, StreamEnd, TextDelta, ToolCall, TurnEnd

logger = logging.getLogger(__name__)

# An agent decides its own next step, so our code must decide when it has to stop.
MAX_TURNS = 6
MAX_CALLS_PER_TURN = 5
MAX_SECONDS = 60
TOOL_SECONDS = 20
MAX_FAILURES = 2  # A failed request may be tried once more, because services recover.


class Step(BaseModel):
    """One use of a tool, shown to people so they can follow what the agent does."""

    id: str
    label: str
    status: Literal["running", "done", "failed"]
    detail: str = ""


async def run_agent(
    gateway: AgentGateway, messages: list[ChatMessage], tools: list[Tool], instructions: str
) -> AsyncIterator[Step | TextDelta | StreamEnd]:
    history = gateway.start_history(messages)
    by_name = {tool.name: tool for tool in tools}
    specs = [tool.spec() for tool in tools]
    finished: dict[str, str] = {}  # Results so far, to avoid repeating work.
    failures: Counter[str] = Counter()
    deadline = time.monotonic() + MAX_SECONDS
    has_text = False

    for turn in range(1, MAX_TURNS + 1):
        # Without tools the model can only answer, so the last turn always ends the loop.
        is_last = turn == MAX_TURNS or time.monotonic() > deadline
        end = TurnEnd(history=[], calls=[], truncated=False)
        starts_new_text = True
        async for part in gateway.stream_turn(history, [] if is_last else specs, instructions):
            if isinstance(part, TurnEnd):
                end = part
                continue
            if starts_new_text and has_text:
                yield TextDelta(text="\n\n")
            starts_new_text, has_text = False, True
            yield part

        if not end.calls or is_last:
            yield StreamEnd(truncated=end.truncated)
            return

        # Every request needs a result, or the provider refuses the next turn.
        history += end.history
        allowed, extra = end.calls[:MAX_CALLS_PER_TURN], end.calls[MAX_CALLS_PER_TURN:]
        steps = [
            Step(id=call.id, label=_label(by_name, call), status="running") for call in allowed
        ]
        for step in steps:
            yield step

        results = await asyncio.gather(
            *(_use_tool(by_name, call, finished, failures) for call in allowed)
        )
        for call, step, (worked, output) in zip(allowed, steps, results, strict=True):
            if worked:
                finished[_key(call)] = output
            else:
                failures[_key(call)] += 1
            status = "done" if worked else "failed"
            shown = by_name[call.name].show(output) if worked else output
            yield step.model_copy(update={"status": status, "detail": shown})
            history.append(gateway.tool_result(call, {"result" if worked else "error": output}))
        for call in extra:
            history.append(gateway.tool_result(call, {"error": "Too many tools at once."}))


def _key(call: ToolCall) -> str:
    return f"{call.name}:{sorted(call.arguments.items())}"


def _label(by_name: dict[str, Tool], call: ToolCall) -> str:
    try:
        tool = by_name[call.name]
        return tool.label(tool.input.model_validate(call.arguments))
    except (KeyError, ValidationError):
        return "Use a tool"


async def _use_tool(
    by_name: dict[str, Tool], call: ToolCall, finished: dict[str, str], failures: Counter[str]
) -> tuple[bool, str]:
    """Run one tool. Problems become text for the model, so it can correct itself."""
    if _key(call) in finished:
        return False, f"You already did this. The result was: {finished[_key(call)]}"
    if failures[_key(call)] >= MAX_FAILURES:
        return False, "This has failed twice, so don't try it again."

    tool = by_name.get(call.name)
    if tool is None:
        return False, "This tool doesn't exist."
    try:
        # The model writes the arguments, so check them like any other untrusted input.
        request = tool.input.model_validate(call.arguments)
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
