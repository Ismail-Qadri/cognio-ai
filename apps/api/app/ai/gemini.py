import json
import logging
from collections.abc import AsyncIterator

import httpx2

from app.ai.gateway import (
    ChatMessage,
    ModelError,
    ModelReply,
    StreamEnd,
    TextDelta,
    ToolCall,
    ToolSpec,
    TurnEnd,
    Usage,
)

logger = logging.getLogger(__name__)

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
SYSTEM_PROMPT = (
    "You are Cognio AI, a helpful assistant. Answer clearly and concisely. "
    "If you are not sure about something, say so. Write maths as plain text, never as LaTeX."
)


class GeminiGateway:
    def __init__(self, client: httpx2.AsyncClient, api_key: str, model: str) -> None:
        self._client = client
        self._headers = {"x-goog-api-key": api_key}
        self._model = model
        self.usage = Usage()

    async def generate(self, prompt: str) -> ModelReply:
        try:
            response = await self._client.post(
                GEMINI_URL, headers=self._headers, json=self._body(prompt)
            )
        except httpx2.RequestError as error:
            raise network_error(error) from error

        if response.is_error:
            raise provider_error(response)
        return self._parse(response.json())

    async def stream(
        self, messages: list[ChatMessage], instructions: str = ""
    ) -> AsyncIterator[TextDelta | StreamEnd]:
        # The model has no memory, so every call sends the conversation again.
        body = self._body(self.start_history(messages), instructions)
        async for event in self._events(body):
            kind = event.get("event_type")
            if kind == "step.delta" and event["delta"].get("type") == "text":
                yield TextDelta(text=event["delta"]["text"])
            elif kind == "interaction.completed":
                yield StreamEnd(truncated=event["interaction"].get("status") == "incomplete")

    def start_history(self, messages: list[ChatMessage]) -> list[dict]:
        return [
            {
                "type": "user_input" if message.role == "user" else "model_output",
                "content": [{"type": "text", "text": message.content}],
            }
            for message in messages
        ]

    def tool_result(self, call: ToolCall, result: dict) -> dict:
        return {
            "type": "function_result",
            "call_id": call.id,
            "name": call.name,
            "result": result,
        }

    async def stream_turn(
        self, history: list[dict], tools: list[ToolSpec], instructions: str
    ) -> AsyncIterator[TextDelta | TurnEnd]:
        body = self._body(history, instructions)
        if tools:
            body["tools"] = [{"type": "function", **tool.model_dump()} for tool in tools]

        # Each turn arrives as steps: thoughts, text and tool requests, each in small pieces.
        steps: dict[int, dict] = {}
        arguments: dict[int, str] = {}
        async for event in self._events(body):
            kind = event.get("event_type")
            if kind == "step.start":
                steps[event["index"]] = dict(event["step"])
            elif kind == "step.delta":
                index, delta = event["index"], event["delta"]
                step = steps[index]
                if delta["type"] == "text":
                    step.setdefault("content", [{"type": "text", "text": ""}])
                    step["content"][0]["text"] += delta["text"]
                    yield TextDelta(text=delta["text"])
                elif delta["type"] == "thought_signature":
                    # The provider refuses the next turn if this is missing.
                    step["signature"] = delta["signature"]
                elif delta["type"] == "arguments_delta":
                    arguments[index] = arguments.get(index, "") + delta["arguments"]
            elif kind == "interaction.completed":
                yield self._turn_end(steps, arguments, event["interaction"].get("status"))

    @staticmethod
    def _turn_end(steps: dict[int, dict], arguments: dict[int, str], status: str) -> TurnEnd:
        calls = []
        for index, step in steps.items():
            if step["type"] != "function_call":
                continue
            try:
                parsed = json.loads(arguments.get(index) or "{}")
            except ValueError:
                parsed = {}
            step["arguments"] = parsed if isinstance(parsed, dict) else {}
            calls.append(ToolCall(id=step["id"], name=step["name"], arguments=step["arguments"]))
        return TurnEnd(history=list(steps.values()), calls=calls, truncated=status == "incomplete")

    async def _events(self, body: dict) -> AsyncIterator[dict]:
        """Send a streaming request and yield each event, up to the one that completes it."""
        self.usage.calls += 1  # Failed calls count too, because they use the limit.
        try:
            async with self._client.stream(
                "POST", GEMINI_URL, headers=self._headers, json=body | {"stream": True}
            ) as response:
                if response.is_error:
                    await response.aread()
                    raise provider_error(response)

                async for line in response.aiter_lines():
                    if not line.startswith("data: {"):
                        continue
                    event = json.loads(line.removeprefix("data: "))
                    if event.get("event_type") == "interaction.completed":
                        self._count(event["interaction"].get("usage") or {})
                        yield event
                        return
                    yield event
        except httpx2.RequestError as error:
            raise network_error(error) from error

        logger.error("Gemini closed the stream before the reply was complete")
        raise ModelError("The reply was interrupted. Please try again.", 502)

    def _count(self, used: dict) -> None:
        self.usage.input_tokens += used.get("total_input_tokens") or 0
        # Thinking isn't shown, but it uses the free limit like written text.
        for kind in ("total_output_tokens", "total_thought_tokens"):
            self.usage.output_tokens += used.get(kind) or 0

    def _body(self, model_input: str | list[dict], instructions: str = "") -> dict:
        return {
            "model": self._model,
            "system_instruction": f"{SYSTEM_PROMPT}\n\n{instructions}".strip(),
            "input": model_input,
            "store": False,
            "generation_config": {"max_output_tokens": 2000, "thinking_level": "low"},
        }

    def _parse(self, data: dict) -> ModelReply:
        text = "".join(
            block["text"]
            for step in data.get("steps", [])
            if step.get("type") == "model_output"
            for block in step.get("content", [])
            if block.get("type") == "text"
        )
        if not text:
            logger.error("Gemini returned no text, status %s", data.get("status"))
            raise ModelError("The AI model returned an empty reply.", 502)

        usage = data.get("usage", {})
        return ModelReply(
            text=text,
            model=data.get("model", self._model),
            input_tokens=usage.get("total_input_tokens", 0),
            output_tokens=usage.get("total_output_tokens", 0),
            truncated=data.get("status") == "incomplete",
        )


def network_error(error: httpx2.RequestError) -> ModelError:
    if isinstance(error, httpx2.TimeoutException):
        return ModelError("The AI model took too long to reply.", 504)
    return ModelError("Could not reach the AI model.", 502)


def provider_error(response: httpx2.Response) -> ModelError:
    if response.status_code == 429:
        return ModelError("The free AI limit has been reached. Please try again later.", 429)
    if response.status_code == 503:
        return ModelError("The AI model is busy. Please try again in a minute.", 503)
    # Log the details for us, but never send them to the user.
    logger.error("Gemini returned %s: %s", response.status_code, response.text[:500])
    return ModelError("The AI model returned an error.", 502)
