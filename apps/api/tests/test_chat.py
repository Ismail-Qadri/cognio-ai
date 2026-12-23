import pytest

from app.ai.gateway import ModelError, ModelReply, StreamEnd, TextDelta, Usage
from app.api.chat import get_gateway
from app.documents.dependencies import get_embedder
from tests.fakes import FakeEmbedder


class FakeGateway:
    """Stands in for Gemini, so tests are free, fast and work offline."""

    def __init__(self, error: ModelError | None = None) -> None:
        self.error = error
        self.usage = Usage()

    async def generate(self, prompt: str) -> ModelReply:
        if self.error:
            raise self.error
        return ModelReply(
            text=f"Reply to {prompt}",
            model="fake",
            input_tokens=1,
            output_tokens=2,
            truncated=False,
        )

    async def stream(self, messages, instructions=""):
        self.received = messages, instructions
        yield TextDelta(text="Hel")
        if self.error:
            raise self.error
        yield TextDelta(text="lo")
        yield StreamEnd(truncated=False)


@pytest.fixture
def client_with(make_client):
    return lambda gateway, **options: make_client(
        overrides={get_gateway: lambda: gateway, get_embedder: FakeEmbedder}, **options
    )


def test_chat_returns_model_reply(client_with):
    response = client_with(FakeGateway()).post("/api/v1/chat", json={"prompt": "hi"})

    assert response.status_code == 200
    assert response.json()["text"] == "Reply to hi"


def test_chat_rejects_empty_prompt(client_with):
    response = client_with(FakeGateway()).post("/api/v1/chat", json={"prompt": ""})

    assert response.status_code == 422


def test_chat_passes_on_model_errors(client_with):
    gateway = FakeGateway(ModelError("Limit reached.", 429))
    response = client_with(gateway).post("/api/v1/chat", json={"prompt": "hi"})

    assert response.status_code == 429
    assert response.json() == {"detail": "Limit reached."}


def test_chat_without_key_returns_503(make_client):
    response = make_client().post("/api/v1/chat", json={"prompt": "hi"})

    assert response.status_code == 503


USER = {"role": "user", "content": "hi"}
ASSISTANT = {"role": "assistant", "content": "hello"}


def test_stream_sends_pieces_then_done(client_with):
    response = client_with(FakeGateway()).post("/api/v1/chat/stream", json={"messages": [USER]})

    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.text == (
        'event: delta\ndata: {"text": "Hel"}\n\n'
        'event: delta\ndata: {"text": "lo"}\n\n'
        'event: done\ndata: {"truncated": false}\n\n'
    )


def test_stream_reports_errors_inside_the_stream(client_with):
    gateway = FakeGateway(ModelError("Model is busy.", 503))
    response = client_with(gateway).post("/api/v1/chat/stream", json={"messages": [USER]})

    assert response.text.endswith('event: error\ndata: {"message": "Model is busy."}\n\n')


@pytest.mark.parametrize(
    "messages",
    [
        [],
        [USER, ASSISTANT],
        [{"role": "user", "content": ""}],
        [{"role": "system", "content": "x"}],
    ],
)
def test_stream_rejects_bad_conversations(client_with, messages):
    response = client_with(FakeGateway()).post("/api/v1/chat/stream", json={"messages": messages})

    assert response.status_code == 422


def left(client) -> int:
    return client.get("/api/v1/auth/me").json()["messages_left"]


@pytest.mark.parametrize("email", [None, "stranger@example.com"])
def test_only_invited_people_can_chat(client_with, email):
    client = client_with(FakeGateway(), signed_in_as=email)

    assert client.post("/api/v1/chat", json={"prompt": "hi"}).status_code == 401
    assert client.post("/api/v1/chat/stream", json={"messages": [USER]}).status_code == 401


def test_daily_limit_is_shared_by_both_chat_endpoints(client_with):
    client = client_with(FakeGateway())
    client.post("/api/v1/chat", json={"prompt": "hi"})
    client.post("/api/v1/chat/stream", json={"messages": [USER]})
    response = client.post("/api/v1/chat/stream", json={"messages": [USER]})

    assert left(client) == 0
    assert response.status_code == 429
    assert "all 2 messages" in response.json()["detail"]


def test_failed_replies_and_bad_requests_are_not_counted(client_with):
    client = client_with(FakeGateway(ModelError("Busy.", 503)))
    client.post("/api/v1/chat", json={"prompt": "hi"})
    client.post("/api/v1/chat/stream", json={"messages": [USER]})
    client.post("/api/v1/chat", json={"prompt": ""})

    assert left(client) == 2
