import json
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator

from app.ai.gateway import ChatMessage, ModelError, ModelGateway, ModelReply, TextDelta
from app.ai.gemini import GeminiGateway
from app.core.config import Settings, get_settings

router = APIRouter(tags=["chat"])


class ChatRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=4000)


class ChatStreamRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=40)

    @field_validator("messages")
    @classmethod
    def check_messages(cls, messages: list[ChatMessage]) -> list[ChatMessage]:
        if messages[-1].role != "user":
            raise ValueError("The last message must come from the user.")
        for message in messages:
            limit = 4000 if message.role == "user" else 20000
            if not 1 <= len(message.content) <= limit:
                raise ValueError(f"A {message.role} message must have 1 to {limit} characters.")
        return messages


def get_gateway(
    request: Request, settings: Annotated[Settings, Depends(get_settings)]
) -> ModelGateway:
    key = settings.gemini_api_key
    if key is None or not key.get_secret_value():
        raise HTTPException(503, "The AI model is not configured.")
    return GeminiGateway(
        request.app.state.http_client, key.get_secret_value(), settings.gemini_model
    )


@router.post("/chat")
async def chat(
    body: ChatRequest, gateway: Annotated[ModelGateway, Depends(get_gateway)]
) -> ModelReply:
    try:
        return await gateway.generate(body.prompt)
    except ModelError as error:
        raise HTTPException(error.status_code, error.message) from error


@router.post("/chat/stream")
async def chat_stream(
    body: ChatStreamRequest, gateway: Annotated[ModelGateway, Depends(get_gateway)]
) -> StreamingResponse:
    return StreamingResponse(
        _events(gateway, body.messages),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


async def _events(gateway: ModelGateway, messages: list[ChatMessage]) -> AsyncIterator[str]:
    """Turn the reply into server-sent events: many "delta", then one "done" or "error"."""
    try:
        async for part in gateway.stream(messages):
            if isinstance(part, TextDelta):
                yield _sse("delta", {"text": part.text})
            else:
                yield _sse("done", {"truncated": part.truncated})
    except ModelError as error:
        # The 200 status has already been sent, so errors travel inside the stream.
        yield _sse("error", {"message": error.message})


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"
