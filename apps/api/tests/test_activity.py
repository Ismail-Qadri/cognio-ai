import asyncio
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import insert, select

from app.activity.record import Record, ToolUse
from app.activity.store import ActivityStore, SavedRecord, activity, summarise
from app.ai.gateway import ModelError
from tests.test_agent import ask, call
from tests.test_approval import SAVE, client_for, decide, pause  # noqa: F401

SECRET_WORDS = "my private salary"


def records(client) -> dict:
    client.portal.call(client.app.state.activity_store.finish_saving)
    return client.get("/api/v1/activity").json()


def test_records_how_an_answer_went(client_for):  # noqa: F811
    client = client_for([call("calculate", expression="6 * 7"), call("invented", "2")], "43", "42")
    client.gateway.report = ["It says 43, but the result is 42."]
    ask(client)
    page = records(client)
    [record] = page["recent"]

    assert (record["kind"], record["outcome"], record["check"]) == ("agent", "done", "corrected")
    assert [tool["name"] for tool in record["tools"]] == ["calculate"]
    assert record["first_text_seconds"] <= record["seconds"]
    assert datetime.fromisoformat(record["at"]).tzinfo
    assert (page["questions"], page["corrections"], page["tokens"]) == (1, 1, 1000)


def test_never_stores_what_people_write(client_for):  # noqa: F811
    client = client_for([call("read_document", document=SECRET_WORDS)], SECRET_WORDS)
    client.post(
        "/api/v1/agent/stream",
        json={"messages": [{"role": "user", "content": SECRET_WORDS}]},
    )
    records(client)

    async def everything():
        async with client.app.state.activity_store._engine.connect() as connection:
            return str((await connection.execute(select(activity))).mappings().all())

    stored = client.portal.call(everything)
    assert "agent" in stored
    assert SECRET_WORDS not in stored


def test_failures_are_counted(client_for):  # noqa: F811
    client = client_for(ModelError("The AI model is busy.", 503))
    ask(client)
    page = records(client)

    assert page["failures"] == 1
    assert page["recent"][0]["error"] == "The AI model is busy."


def test_an_approval_belongs_to_the_same_question(client_for):  # noqa: F811
    client = client_for(SAVE, "Saved.")
    decide(client, pause(client))
    page = records(client)

    assert [one["kind"] for one in page["recent"]] == ["approval", "agent"]
    assert page["recent"][1]["outcome"] == "waiting"
    assert page["questions"] == 1


def test_people_see_only_their_own_activity(client_for, settings):  # noqa: F811
    zed = client_for("Hi")
    ask(zed)
    records(zed)
    amy = client_for("Hi", email="amy@example.com")

    assert records(amy)["questions"] == 0
    assert amy.get("/api/v1/activity?everyone=true").status_code == 403

    settings.owner_email = "Amy@example.com"
    everyone = amy.get("/api/v1/activity?everyone=true")
    assert everyone.json()["questions"] == 1
    assert "zed@example.com" not in everyone.text


def test_a_broken_record_never_breaks_an_answer(client_for, monkeypatch):  # noqa: F811
    client = client_for("Hi")
    monkeypatch.setattr("app.activity.store.insert", None)

    assert "event: done" in ask(client).text
    assert records(client)["questions"] == 0


def saved(seconds: float, **changes) -> SavedRecord:
    values = {"kind": "agent", "outcome": "done", "seconds": seconds, "at": datetime.now(UTC)}
    return SavedRecord(**(values | changes))


def test_slow_answers_are_not_hidden_by_an_average():
    summary = summarise([saved(1)] * 90 + [saved(30)] * 10 + [saved(99, outcome="failed")])

    assert (summary.typical_seconds, summary.slow_seconds) == (1, 30)


def test_tools_are_sorted_by_use():
    tools = [ToolUse(name="calculate", seconds=1, worked=True)]
    tools += [ToolUse(name="get_weather", seconds=s, worked=s < 5) for s in (2, 9)]
    first, second = summarise([saved(1, tools=tools)]).tools

    assert (first.name, first.uses, first.failures) == ("get_weather", 2, 1)
    assert second.name == "calculate"


def test_nothing_recorded_yet():
    assert summarise([]).typical_seconds is None


@pytest.mark.parametrize(("days", "left"), [(29, 1), (31, 0)])
def test_old_records_are_removed(client_for, days, left):  # noqa: F811
    store: ActivityStore = client_for("Hi").app.state.activity_store

    async def age_and_clean():
        record = Record(kind="chat", outcome="done", seconds=1).model_dump()
        when = datetime.now(UTC) - timedelta(days=days)
        async with store._engine.begin() as connection:
            await connection.execute(
                insert(activity), record | {"id": uuid4(), "email": "a", "at": when}
            )
        await store.remove_old()
        async with store._engine.connect() as connection:
            return len((await connection.execute(select(activity))).all())

    assert asyncio.run(age_and_clean()) == left
