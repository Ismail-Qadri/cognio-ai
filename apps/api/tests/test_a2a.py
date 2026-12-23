import pytest
from a2a.helpers import new_text_message
from a2a.types import AgentCard, AgentInterface, Role, SendMessageRequest
from google.protobuf.json_format import MessageToDict
from pydantic import SecretStr

from app.partners.client import UnsafeAddress, check_address
from app.partners.server import PATH, PlacesAgent
from tests.test_agent import ScriptedGateway, call

KEY = "k" * 40
CARD = "/.well-known/agent-card.json"
FIND = [call("find_places", near="Old Town", category="hospital")]


@pytest.fixture
def partner(settings, make_client, monkeypatch):
    def make(*turns, key=KEY, limit=20):
        settings.a2a_key = SecretStr(key)
        settings.a2a_daily_messages = limit
        gateway = ScriptedGateway(*turns)
        monkeypatch.setattr(PlacesAgent, "gateway", lambda _: gateway)
        client = make_client(None)
        client.gateway = gateway
        return client

    return make


def send(client, text="Hospitals near Old Town?", key=KEY):
    message = new_text_message(text, role=Role.ROLE_USER)
    body = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "SendMessage",
        "params": MessageToDict(SendMessageRequest(message=message)),
    }
    headers = {"Authorization": f"Bearer {key}", "A2A-Version": "1.0"}
    return client.post(PATH, json=body, headers=headers)


@pytest.mark.parametrize("key", ["", "too-short"])
def test_it_is_off_without_a_long_key(partner, key):
    client = partner("Hi", key=key)

    assert client.get(CARD).status_code == 404
    assert send(client, key=key).status_code == 404


def test_the_card_is_public_and_tells_how_to_connect(partner):
    card = partner("Hi").get(CARD).json()

    assert card["supportedInterfaces"][0]["url"] == f"http://127.0.0.1:8000{PATH}"
    assert card["securitySchemes"]["key"]["httpAuthSecurityScheme"]["scheme"] == "Bearer"
    assert KEY not in str(card)


def test_another_agent_gets_an_answer(partner):
    client = partner(FIND, "Near Hospital, 1.1 km.")
    [part] = send(client).json()["result"]["message"]["parts"]

    assert part["text"].startswith("Near Hospital, 1.1 km.")
    assert "OpenStreetMap" in part["text"]


def test_other_agents_only_get_public_tools(partner):
    client = partner("Hi")
    send(client)

    assert set(client.gateway.tools_offered[0]) == {
        "calculate",
        "get_weather",
        "find_places",
        "measure_distance",
    }


@pytest.mark.parametrize("key", ["", "wrong", KEY + "x"])
def test_a_wrong_key_is_refused_before_anything_runs(partner, key):
    client = partner("Hi")

    assert send(client, key=key).status_code == 401
    assert client.gateway.tools_offered == []


def test_there_is_a_daily_limit(partner):
    client = partner("Hi", limit=1)

    assert "result" in send(client).json()
    assert "daily limit" in send(client).json()["error"]["message"]


def test_long_questions_are_refused(partner):
    client = partner("Hi")

    assert "error" in send(client, "x" * 2001).json()
    assert send(client, "x" * 30_000).status_code == 413
    assert client.gateway.tools_offered == []


@pytest.mark.parametrize(
    ("expected", "in_card", "is_safe"),
    [
        ("https://cognio.example", "https://cognio.example/api", True),
        ("http://127.0.0.1:8000", "http://127.0.0.1:8000/api", True),
        ("https://cognio.example", "https://evil.example/api", False),
        ("https://cognio.example", "http://cognio.example/api", False),
        ("http://cognio.example", "http://cognio.example/api", False),
    ],
)
def test_our_key_is_only_sent_to_the_expected_address(expected, in_card, is_safe):
    card = AgentCard(supported_interfaces=[AgentInterface(url=in_card)])
    if is_safe:
        check_address(expected, card)
    else:
        with pytest.raises(UnsafeAddress):
            check_address(expected, card)
