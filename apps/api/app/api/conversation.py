"""Shared by every endpoint that takes a conversation and streams a reply."""

import json

from pydantic import BaseModel, Field, field_validator

from app.ai.gateway import ChatMessage

# "no-transform" stops servers in between from compressing, which would hold text back.
STREAM_HEADERS = {"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"}


class Conversation(BaseModel):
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


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"
