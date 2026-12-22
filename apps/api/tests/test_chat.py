import pytest
from fastapi.testclient import TestClient

from app.ai.gateway import ModelError, ModelReply, StreamEnd, TextDelta
from app.api.chat import get_gateway
from app.core.config import Settings, get_settings
from app.main import create_app


class FakeGateway:
    """Stands in for Gemini, so tests are free, fast and work offline."""

    def __init__(self, error: ModelError | None = None) -> None:
        self.error = error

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

    async def stream(self, messages):
        yield TextDelta(text="Hel")
        if self.error:
            raise self.error
        yield TextDelta(text="lo")
        yield StreamEnd(truncated=False)


def client_with(gateway: FakeGateway) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_gateway] = lambda: gateway
    return TestClient(app)


def test_chat_returns_model_reply():
    response = client_with(FakeGateway()).post("/api/v1/chat", json={"prompt": "hi"})

    assert response.status_code == 200
    assert response.json()["text"] == "Reply to hi"


def test_chat_rejects_empty_prompt():
    response = client_with(FakeGateway()).post("/api/v1/chat", json={"prompt": ""})

    assert response.status_code == 422


def test_chat_passes_on_model_errors():
    gateway = FakeGateway(ModelError("Limit reached.", 429))
    response = client_with(gateway).post("/api/v1/chat", json={"prompt": "hi"})

    assert response.status_code == 429
    assert response.json() == {"detail": "Limit reached."}


def test_chat_without_key_returns_503():
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(gemini_api_key=None)
    response = TestClient(app).post("/api/v1/chat", json={"prompt": "hi"})

    assert response.status_code == 503


USER = {"role": "user", "content": "hi"}
ASSISTANT = {"role": "assistant", "content": "hello"}


def test_stream_sends_pieces_then_done():
    response = client_with(FakeGateway()).post("/api/v1/chat/stream", json={"messages": [USER]})

    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.text == (
        'event: delta\ndata: {"text": "Hel"}\n\n'
        'event: delta\ndata: {"text": "lo"}\n\n'
        'event: done\ndata: {"truncated": false}\n\n'
    )


def test_stream_reports_errors_inside_the_stream():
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
def test_stream_rejects_bad_conversations(messages):
    response = client_with(FakeGateway()).post("/api/v1/chat/stream", json={"messages": messages})

    assert response.status_code == 422


def test_browsers_accept_only_the_web_app_origin():
    client = client_with(FakeGateway())
    allowed = client.get("/api/v1/health", headers={"Origin": "http://localhost:3000"})
    blocked = client.get("/api/v1/health", headers={"Origin": "https://evil.example"})

    assert allowed.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "access-control-allow-origin" not in blocked.headers
