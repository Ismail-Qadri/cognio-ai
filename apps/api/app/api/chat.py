from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.activity.record import Stopwatch
from app.ai.gateway import ModelError, ModelGateway, ModelReply, TextDelta
from app.ai.gemini import GeminiGateway
from app.api.activity import Activity
from app.api.conversation import STREAM_HEADERS, Conversation, sse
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


class ChatStreamRequest(Conversation):
    use_documents: bool = False


def get_gateway(
    request: Request, settings: Annotated[Settings, Depends(get_settings)]
) -> GeminiGateway:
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
    activity: Activity,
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

    watch = Stopwatch("documents" if body.use_documents else "chat")

    async def events() -> AsyncIterator[str]:
        """Turn the reply into server-sent events: many "delta", then one "done" or "error"."""
        if chunks:
            yield sse("sources", {"sources": [chunk.model_dump() for chunk in chunks]})
        try:
            async for part in gateway.stream(messages, instructions):
                if isinstance(part, TextDelta):
                    watch.text_arrived()
                    yield sse("delta", {"text": part.text})
                else:
                    watch.outcome = "done"
                    yield sse("done", {"truncated": part.truncated})
        except ModelError as error:
            # The 200 status has already been sent, so errors travel inside the stream.
            watch.failed(error.message)
            await limiter.give_back(user.email, day)
            yield sse("error", {"message": error.message})
        finally:
            activity.save_soon(user.email, watch.record(gateway.usage))

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers=STREAM_HEADERS,
    )
