import json
import logging
from collections.abc import AsyncIterator

import httpx2

from app.ai.gateway import ChatMessage, ModelError, ModelReply, StreamEnd, TextDelta

logger = logging.getLogger(__name__)

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
SYSTEM_PROMPT = (
    "You are Cognio AI, a helpful assistant. Answer clearly and concisely. "
    "If you are not sure about something, say so."
)


class GeminiGateway:
    def __init__(self, client: httpx2.AsyncClient, api_key: str, model: str) -> None:
        self._client = client
        self._headers = {"x-goog-api-key": api_key}
        self._model = model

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
        history = [
            {
                "type": "user_input" if message.role == "user" else "model_output",
                "content": [{"type": "text", "text": message.content}],
            }
            for message in messages
        ]
        try:
            async with self._client.stream(
                "POST",
                GEMINI_URL,
                headers=self._headers,
                json=self._body(history, instructions) | {"stream": True},
            ) as response:
                if response.is_error:
                    await response.aread()
                    raise provider_error(response)

                async for line in response.aiter_lines():
                    if not line.startswith("data: {"):
                        continue
                    event = json.loads(line.removeprefix("data: "))
                    kind = event.get("event_type")
                    if kind == "step.delta" and event["delta"].get("type") == "text":
                        yield TextDelta(text=event["delta"]["text"])
                    elif kind == "interaction.completed":
                        status = event["interaction"].get("status")
                        yield StreamEnd(truncated=status == "incomplete")
                        return
        except httpx2.RequestError as error:
            raise network_error(error) from error

        logger.error("Gemini closed the stream before the reply was complete")
        raise ModelError("The reply was interrupted. Please try again.", 502)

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
