from dataclasses import dataclass, field
from time import monotonic
from typing import Literal

from pydantic import BaseModel

from app.ai.gateway import Usage

Kind = Literal["chat", "documents", "agent", "approval", "a2a"]
Outcome = Literal["done", "waiting", "failed", "stopped"]


class ToolUse(BaseModel):
    name: str
    seconds: float
    worked: bool


class Record(BaseModel):
    kind: Kind
    outcome: Outcome
    error: str = ""  # Our own message, which never holds private text.
    seconds: float
    first_text_seconds: float | None = None
    model_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    check: str = ""  # What the checking agent found.
    tools: list[ToolUse] = []


@dataclass
class Stopwatch:
    """Follows one answer. If nobody says how it ended, the reader closed the page."""

    kind: Kind
    outcome: Outcome = "stopped"
    error: str = ""
    first_text_seconds: float | None = None
    started: float = field(default_factory=monotonic)

    def text_arrived(self) -> None:
        if self.first_text_seconds is None:
            self.first_text_seconds = round(monotonic() - self.started, 2)

    def failed(self, message: str) -> None:
        self.outcome, self.error = "failed", message

    def record(self, usage: Usage, tools: list[ToolUse] = (), check: str = "") -> Record:
        return Record(
            kind=self.kind,
            outcome=self.outcome,
            error=self.error,
            seconds=round(monotonic() - self.started, 2),
            first_text_seconds=self.first_text_seconds,
            model_calls=usage.calls,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            check=check,
            tools=list(tools),
        )
