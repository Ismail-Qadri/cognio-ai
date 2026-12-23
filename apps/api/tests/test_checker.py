from app.agents.graph import AnswerReplaced
from app.ai.gateway import ModelError, StreamEnd, TextDelta
from tests.test_agent import CHECKED, ScriptedGateway, call, run

WORK = [call("calculate", expression="6 * 7")]


def test_the_checker_sees_the_results_but_not_the_other_agents_work():
    gateway = ScriptedGateway(WORK, "It is 43.")
    run(gateway)

    [page] = gateway.checked
    assert "42" in page
    assert "It is 43." in page


def test_an_answer_without_tools_is_not_checked():
    gateway = ScriptedGateway("Hello!")

    assert run(gateway) == [TextDelta(text="Hello!"), StreamEnd(truncated=False)]
    assert gateway.checked == []


def test_a_mistake_is_corrected():
    gateway = ScriptedGateway(WORK, "It is 43.", "It is 42.")
    gateway.report = ["It says 43, but the result is 42."]
    *_, replaced, step, end = run(gateway)

    assert replaced == AnswerReplaced(text="It is 42.")
    assert (step.status, step.detail) == (
        "done",
        "Corrected:\n- It says 43, but the result is 42.",
    )
    assert end == StreamEnd(truncated=False)
    assert gateway.tools_offered[-1] == []  # A correction can't start new work.


def test_the_answer_stays_when_the_checker_fails():
    gateway = ScriptedGateway(WORK, "It is 42.")
    gateway.report = ModelError("Busy.", 429)
    *_, step, end = run(gateway)

    assert (step.status, step.label) == ("failed", "This answer couldn't be checked")
    assert end == StreamEnd(truncated=False)


def test_a_failed_correction_still_warns_people():
    gateway = ScriptedGateway(WORK, "It is 43.", ModelError("Busy.", 429))
    gateway.report = ["It says 43, but the result is 42."]
    parts = run(gateway)

    assert not any(isinstance(part, AnswerReplaced) for part in parts)
    assert parts[-2].label == "Possible mistakes in this answer"
    assert "42" in parts[-2].detail
    assert parts[-2] != CHECKED
