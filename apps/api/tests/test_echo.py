from fastapi.testclient import TestClient

from app.main import create_app


def test_echo_returns_prompt_and_count():
    response = TestClient(create_app()).post("/api/v1/echo", json={"prompt": "hello"})

    assert response.status_code == 200
    assert response.json() == {"prompt": "hello", "character_count": 5}


def test_echo_rejects_empty_prompt():
    response = TestClient(create_app()).post("/api/v1/echo", json={"prompt": ""})

    assert response.status_code == 422
    assert response.json()["detail"][0]["type"] == "string_too_short"
