from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from pydantic import BaseModel

from app.ai.gateway import ToolSpec


class ToolError(Exception):
    """The tool couldn't do its job. The model reads the message and can try something else."""


@dataclass(frozen=True)
class Tool[Input: BaseModel]:
    name: str
    description: str  # The model chooses tools by reading this, so be clear about when to use it.
    input: type[Input]
    run: Callable[[Input], Awaitable[str]]
    label: Callable[[Input], str]  # What people see while the tool is running.
    show: Callable[[str], str] = str  # Turns the result into something people can read.
    # Set this for every tool that changes something. The agent then stops, shows people this
    # preview, and runs the tool only if they approve.
    preview: Callable[[Input], str] | None = None

    def spec(self) -> ToolSpec:
        schema = self.input.model_json_schema()
        return ToolSpec(
            name=self.name,
            description=self.description,
            parameters={
                "type": "object",
                "properties": schema["properties"],
                "required": schema.get("required", []),
            },
        )
