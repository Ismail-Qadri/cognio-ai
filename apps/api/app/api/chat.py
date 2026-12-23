import json
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator

from app.ai.gateway import ChatMessage, ModelError, ModelGateway, ModelReply, TextDelta
from app.ai.gemini import GeminiGateway
from app.auth.dependencies import CurrentUser
from app.core.config import Settings, get_settings
from app.documents.dependencies import CurrentEmbedder, Store
from app.documents.prompt import INSTRUCTIONS, add_excerpts, search_text
from app.documents.store import FoundChunk
from app.usage.dependencies import Limiter, use_message

router = APIRouter(tags=["chat"])

CHUNKS_PER_QUESTION = 6


class ChatRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=4000)


class ChatStreamRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=40)
    use_documents: bool = False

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
    body: ChatRequest,
    user: CurrentUser,
    limiter: Limiter,
    gateway: Annotated[ModelGateway, Depends(get_gateway)],
) -> ModelReply:
    day = await use_message(user, limiter)
    try:
        return await gateway.generate(body.prompt)
    except ModelError as error:
        await limiter.give_back(user.email, day)
        raise HTTPException(error.status_code, error.message) from error


@router.post("/chat/stream")
async def chat_stream(
    body: ChatStreamRequest,
    user: CurrentUser,
    limiter: Limiter,
    store: Store,
    embedder: CurrentEmbedder,
    gateway: Annotated[ModelGateway, Depends(get_gateway)],
) -> StreamingResponse:
    day = await use_message(user, limiter)
    messages, instructions = body.messages, ""
    chunks: list[FoundChunk] = []
    if body.use_documents:
        try:
            vector = await embedder.embed_question(search_text(messages))
        except ModelError as error:
            await limiter.give_back(user.email, day)
            raise HTTPException(error.status_code, error.message) from error
        chunks = await store.search(user.email, vector, messages[-1].content, CHUNKS_PER_QUESTION)
        if not chunks:
            await limiter.give_back(user.email, day)
            raise HTTPException(409, "Add a document first, then ask about it.")
        messages, instructions = add_excerpts(messages, chunks), INSTRUCTIONS

    async def events() -> AsyncIterator[str]:
        """Turn the reply into server-sent events: many "delta", then one "done" or "error"."""
        if chunks:
            yield _sse("sources", {"sources": [chunk.model_dump() for chunk in chunks]})
        try:
            async for part in gateway.stream(messages, instructions):
                if isinstance(part, TextDelta):
                    yield _sse("delta", {"text": part.text})
                else:
                    yield _sse("done", {"truncated": part.truncated})
        except ModelError as error:
            # The 200 status has already been sent, so errors travel inside the stream.
            await limiter.give_back(user.email, day)
            yield _sse("error", {"message": error.message})

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        # "no-transform" stops servers in between from compressing, which would hold text back.
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"
