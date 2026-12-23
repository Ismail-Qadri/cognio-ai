from collections.abc import AsyncIterator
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


class ModelError(Exception):
    """A model call failed. The message is safe to show to users."""

    def __init__(self, message: str, status_code: int) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class ModelGateway(Protocol):
    """What the rest of the app needs from any AI provider."""

    async def generate(self, prompt: str) -> ModelReply: ...

    def stream(
        self, messages: list[ChatMessage], instructions: str = ""
    ) -> AsyncIterator[TextDelta | StreamEnd]: ...
