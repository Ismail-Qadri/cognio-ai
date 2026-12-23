import asyncio
import uuid
from datetime import timedelta

import pytest

from app.agents import runs
from app.ai.gateway import ModelError
from app.api.chat import get_gateway
from app.documents.dependencies import get_embedder
from tests.fakes import FakeEmbedder, make_pdf
from tests.test_agent import CHECK, ScriptedGateway, ask, call, events_from

SAVE = [call("save_note", title="Leave", content="24 days a year")]


@pytest.fixture
def client_for(make_client):
    def make(*turns, email="zed@example.com"):
        gateway = ScriptedGateway(*turns)
        overrides = {get_gateway: lambda: gateway, get_embedder: FakeEmbedder}
        client = make_client(email, overrides)
        client.gateway = gateway
        return client

    return make


def decide(client, run_id, approved=True):
    return client.post(f"/api/v1/agent/runs/{run_id}/decision", json={"approved": approved})


def pause(client) -> str:
    name, data = events_from(ask(client))[-1]
    assert name == "approval"
    return data["run_id"]


def titles(client) -> list[str]:
    return [note["title"] for note in client.get("/api/v1/notes").json()]


def test_nothing_is_saved_before_approval(client_for):
    client = client_for(SAVE, "Saved.")
    events = events_from(ask(client))

    assert [name for name, _ in events] == ["approval"]
    assert events[0][1]["actions"] == [
        {"label": "Save the note “Leave”", "preview": "24 days a year"}
    ]
    assert titles(client) == []


def test_approval_saves_the_note_and_continues(client_for):
    client = client_for(SAVE, "Saved.")
    events = events_from(decide(client, pause(client)))

    assert [name for name, _ in events] == ["step", "step", "delta", *CHECK, "done"]
    assert events[1][1]["status"] == "done"
    assert titles(client) == ["Leave"]
    assert client.get("/api/v1/auth/me").json()["messages_left"] == 1  # One message in total.


def test_refusal_saves_nothing_and_tells_the_model(client_for):
    client = client_for(SAVE, "Okay, I didn't save it.")
    events = events_from(decide(client, pause(client), approved=False))

    assert events[-1][0] == "done"
    assert titles(client) == []
    assert "said no" in client.gateway.results[0]["error"]


def test_a_paused_run_survives_a_restart(client_for):
    run_id = pause(client_for(SAVE))

    # A new client starts the whole app again, with the same database.
    restarted = client_for("Saved.")
    assert events_from(decide(restarted, run_id))[-1][0] == "done"
    assert titles(restarted) == ["Leave"]


def test_a_decision_works_only_once(client_for):
    client = client_for(SAVE, "Saved.")
    run_id = pause(client)

    assert decide(client, run_id).status_code == 200
    assert decide(client, run_id).status_code == 409
    assert titles(client) == ["Leave"]


def test_people_cannot_decide_or_read_for_each_other(client_for):
    zed = client_for(SAVE, "Saved.")
    amy = client_for("Hello", email="amy@example.com")
    run_id = pause(zed)

    assert decide(amy, run_id).status_code == 409
    assert decide(client_for("Hello", email=None), run_id).status_code == 401
    decide(zed, run_id)
    assert titles(amy) == []
    note_id = zed.get("/api/v1/notes").json()[0]["id"]
    assert amy.delete(f"/api/v1/notes/{note_id}").status_code == 404
    assert zed.delete(f"/api/v1/notes/{note_id}").status_code == 204


def test_each_new_action_needs_its_own_approval(client_for):
    another = [call("save_note", "2", title="Second", content="More")]
    client = client_for(SAVE, another, "Both saved.")
    first = events_from(decide(client, pause(client)))

    assert first[-1][0] == "approval"
    assert titles(client) == ["Leave"]
    decide(client, first[-1][1]["run_id"])
    assert sorted(titles(client)) == ["Leave", "Second"]


def test_reading_tools_and_invalid_requests_do_not_ask(client_for):
    client = client_for([call("read_notes")], [call("save_note", title="", content="x")], "Hm.")

    assert "approval" not in [name for name, _ in events_from(ask(client))]
    assert "Wrong input" in client.gateway.results[1]["error"]


def test_source_numbers_continue_after_a_pause(client_for):
    client = client_for(
        [call("search_documents", query="leave")],
        SAVE,
        [call("search_documents", "3", query="office")],
        "Done [1][2].",
    )
    pdf = make_pdf("Staff get 24 days of leave.", "The office opens at nine.")
    client.post("/api/v1/documents", files={"file": ("handbook.pdf", pdf)})
    before = events_from(ask(client))
    sources = next(data for name, data in before if name == "sources")["sources"]
    after = events_from(decide(client, before[-1][1]["run_id"]))

    assert len(sources) == 2
    # Both pages already have numbers, so the second search adds no new ones.
    assert "sources" not in [name for name, _ in after]
    assert 'number="2"' in client.gateway.results[2]["result"]


def saved_threads(client) -> list:
    async def collect():
        saver = client.app.state.agent.checkpointer
        return [one async for one in saver.alist(None)]

    return client.portal.call(collect)


def test_finished_runs_leave_nothing_behind(client_for):
    client = client_for(SAVE, "Saved.")
    run_id = pause(client)
    assert saved_threads(client)

    decide(client, run_id)
    assert saved_threads(client) == []


def test_model_error_after_approval_is_reported_and_the_note_is_kept(client_for):
    client = client_for(SAVE, ModelError("Busy.", 503))
    events = events_from(decide(client, pause(client)))

    assert events[-1] == ("error", {"message": "Busy."})
    assert titles(client) == ["Leave"]


def test_old_paused_runs_are_forgotten(client_for, monkeypatch):
    client = client_for(SAVE, "Hello")
    run_id = pause(client)
    monkeypatch.setattr(runs, "KEEP_PAUSED_RUNS", timedelta(0))
    ask(client)

    assert decide(client, run_id).status_code == 409


def test_saving_the_same_note_twice_keeps_one(client_for):
    client = client_for("Hello")

    async def save_twice():
        note_id = uuid.uuid4()
        store = client.app.state.note_store
        await asyncio.gather(*(store.add("zed@example.com", note_id, "A", "B") for _ in range(2)))

    client.portal.call(save_twice)
    assert titles(client) == ["A"]
