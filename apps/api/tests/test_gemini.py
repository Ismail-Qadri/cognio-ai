import asyncio
import json

import httpx2
import pytest

from app.ai.gateway import ChatMessage, ModelError, ModelReply, StreamEnd, TextDelta, Usage
from app.ai.gemini import GeminiGateway

GOOD_REPLY = {
    "status": "completed",
    "model": "gemini-test",
    "usage": {"total_input_tokens": 15, "total_output_tokens": 26},
    "steps": [
        {"type": "thought"},
        {"type": "model_output", "content": [{"type": "text", "text": "Hello!"}]},
    ],
}


def generate(handler) -> ModelReply:
    """Run the gateway against a fake network."""

    async def run() -> ModelReply:
        async with httpx2.AsyncClient(transport=httpx2.MockTransport(handler)) as client:
            return await GeminiGateway(client, "secret-key", "gemini-test").generate("hi")

    return asyncio.run(run())


def test_reads_text_and_token_counts():
    reply = generate(lambda request: httpx2.Response(200, json=GOOD_REPLY))

    assert reply.text == "Hello!"
    assert (reply.input_tokens, reply.output_tokens) == (15, 26)
    assert reply.truncated is False


def test_marks_cut_off_replies():
    reply = generate(lambda r: httpx2.Response(200, json={**GOOD_REPLY, "status": "incomplete"}))

    assert reply.truncated is True


@pytest.mark.parametrize(("upstream", "expected"), [(429, 429), (503, 503), (400, 502), (500, 502)])
def test_maps_provider_errors(upstream, expected):
    with pytest.raises(ModelError) as caught:
        generate(lambda request: httpx2.Response(upstream, text="private details"))

    assert caught.value.status_code == expected
    assert "private details" not in caught.value.message


def test_timeout_becomes_504():
    def too_slow(request):
        raise httpx2.ReadTimeout("slow")

    with pytest.raises(ModelError) as caught:
        generate(too_slow)

    assert caught.value.status_code == 504


def test_empty_reply_is_an_error():
    with pytest.raises(ModelError):
        generate(lambda r: httpx2.Response(200, json={"status": "completed", "steps": []}))


HISTORY = [
    ChatMessage(role="user", content="I am Zed."),
    ChatMessage(role="assistant", content="Hi Zed."),
    ChatMessage(role="user", content="Who am I?"),
]


def stream(handler) -> list[TextDelta | StreamEnd]:
    async def run() -> list[TextDelta | StreamEnd]:
        async with httpx2.AsyncClient(transport=httpx2.MockTransport(handler)) as client:
            gateway = GeminiGateway(client, "secret-key", "gemini-test")
            return [part async for part in gateway.stream(HISTORY)]

    return asyncio.run(run())


def sse(*events: dict) -> str:
    return "".join(f"data: {json.dumps(event)}\n\n" for event in events) + "data: [DONE]\n\n"


DELTA = {"event_type": "step.delta", "delta": {"type": "text", "text": "Zed"}}
SIGNATURE = {"event_type": "step.delta", "delta": {"type": "thought_signature", "signature": "x"}}
COMPLETED = {"event_type": "interaction.completed", "interaction": {"status": "completed"}}


def test_stream_sends_history_and_yields_only_text():
    sent = {}

    def handler(request):
        sent.update(json.loads(request.content))
        return httpx2.Response(200, text=sse(SIGNATURE, DELTA, COMPLETED))

    assert stream(handler) == [TextDelta(text="Zed"), StreamEnd(truncated=False)]
    assert [step["type"] for step in sent["input"]] == ["user_input", "model_output", "user_input"]


def test_interrupted_stream_is_an_error():
    with pytest.raises(ModelError):
        stream(lambda request: httpx2.Response(200, text=sse(DELTA)))


def test_stream_maps_provider_errors():
    with pytest.raises(ModelError) as caught:
        stream(lambda request: httpx2.Response(429, text="private details"))

    assert caught.value.status_code == 429


def test_counts_what_was_used_including_thinking():
    used = {"total_input_tokens": 40, "total_output_tokens": 9, "total_thought_tokens": 6}
    done = COMPLETED | {"interaction": {"status": "completed", "usage": used}}

    async def ask() -> Usage:
        transport = httpx2.MockTransport(lambda _: httpx2.Response(200, text=sse(DELTA, done)))
        async with httpx2.AsyncClient(transport=transport) as client:
            gateway = GeminiGateway(client, "key", "model")
            for _ in range(2):
                async for _ in gateway.stream([ChatMessage(role="user", content="hi")]):
                    pass
            return gateway.usage

    assert asyncio.run(ask()) == Usage(calls=2, input_tokens=80, output_tokens=30)
