from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Literal, Protocol

from pydantic import BaseModel


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ModelReply(BaseModel):
    """One reply, in the same shape whichever provider produced it."""

    text: str
    model: str
    input_tokens: int
    output_tokens: int
    truncated: bool


class TextDelta(BaseModel):
    """A small piece of a streamed reply."""

    text: str


class StreamEnd(BaseModel):
    """Sent once, after the last piece of a streamed reply."""

    truncated: bool


class ToolSpec(BaseModel):
    """What the model is told about a tool. It never sees the code."""

    name: str
    description: str
    parameters: dict


class ToolCall(BaseModel):
    """The model's request to use a tool. Our code decides whether and how to run it."""

    id: str
    name: str
    arguments: dict


class TurnEnd(BaseModel):
    """Sent after each turn of an agent.

    `history` holds the model's own record of the turn. It must be sent back unchanged.
    """

    history: list[dict]
    calls: list[ToolCall]
    truncated: bool


@dataclass
class Usage:
    """What one gateway has used so far. Each question gets its own gateway."""

    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0


class ModelError(Exception):
    """A model call failed. The message is safe to show to users."""

    def __init__(self, message: str, status_code: int) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class ModelGateway(Protocol):
    """What the rest of the app needs from any AI provider."""

    usage: Usage

    async def generate(self, prompt: str) -> ModelReply: ...

    def stream(
        self, messages: list[ChatMessage], instructions: str = ""
    ) -> AsyncIterator[TextDelta | StreamEnd]: ...


class AgentGateway(Protocol):
    """What an agent needs from an AI provider. History items use the provider's own format."""

    usage: Usage

    def start_history(self, messages: list[ChatMessage]) -> list[dict]: ...

    def tool_result(self, call: ToolCall, result: dict) -> dict: ...

    def stream_turn(
        self, history: list[dict], tools: list[ToolSpec], instructions: str
    ) -> AsyncIterator[TextDelta | TurnEnd]: ...
