"""The transport-free engine that the server and the browser both run."""

import json
import sys

import pytest

from samanvay.core.models import ErrorMessage, MissionStateMessage, WSMessage
from samanvay.run.engine import Engine

OBJECTIVE = "Assess the whole area, then search sectors B and C, deliver medkits to anyone found"


def _ask(engine: Engine, **message: object) -> list[WSMessage]:
    refused, heard = engine.receive(json.dumps(message))
    return [*refused, *heard]


def test_a_shared_link_reproduces_the_run_exactly() -> None:
    first = Engine("F1", 5, "practice", n_rollouts=8)
    _ask(first, type="MISSION_SUBMIT", objective=OBJECTIVE)
    _ask(first, type="MISSION_CONFIRM")
    for second in range(120):
        first.step()
        if second == 30:
            _ask(first, type="INJECT_EVENT", event_type="COMMS_LOSS", agent_id="rover-1")
        if second == 60:
            _ask(first, type="OPERATOR_COMMAND", agent_id="scout-1", target_cell=[20, 20])
    inputs = first.state().payload.inputs
    assert [i["input"] for i in inputs] == ["submit", "confirm", "inject", "command"]

    second_run = Engine("F1", 42, "practice", n_rollouts=8)
    link = json.loads(json.dumps(inputs))
    _ask(second_run, type="SIM_CONTROL", action="reset", family="F1", seed=5, zone="practice", inputs=link)
    assert second_run.running
    for _ in range(120):
        second_run.step()
    assert second_run.mission.log.last_hash == first.mission.log.last_hash


@pytest.mark.parametrize(
    "bad", [{"input": "shell"}, {"input": "inject", "origin": "scheduled"}, {"input": "end", "x": 1}]
)
def test_a_link_can_only_do_what_an_operator_can(bad: dict[str, object]) -> None:
    engine = Engine("F1", 5, "practice", n_rollouts=8)
    answer = _ask(engine, type="SIM_CONTROL", action="reset", seed=6, inputs=[{"t": 0.0, **bad}])
    assert isinstance(answer[0], ErrorMessage) and engine.mission.seed == 5


def test_hand_placed_ground_truth_stays_out_of_the_belief() -> None:
    setup = {"survivors": [{"cell": [30, 30], "urgency": "critical"}], "rubble": [[24, 20]], "water": [[25, 16]]}
    engine = Engine("F1", 5, "practice", n_rollouts=8)
    _ask(engine, type="SIM_CONTROL", action="reset", seed=5, zone="practice", setup=setup)
    truth = engine.mission.sim._truth
    assert [s.cell for s in truth.survivors.values()] == [(30, 30)]
    assert truth.realized_terrain[20][24] == "rubble" and truth.realized_terrain[16][25] == "water"
    belief = engine.mission.belief
    assert belief.observed_terrain[20][24] != "rubble" and not belief.detections


def test_the_rival_faces_the_same_disaster_and_the_same_events() -> None:
    engine = Engine("F1", 5, "practice", rival="B1", n_rollouts=8)
    assert engine.rival is not None
    _ask(engine, type="MISSION_SUBMIT", objective=OBJECTIVE)
    _ask(engine, type="MISSION_CONFIRM")
    kinds = {m.type for m in engine.step()}
    assert "RIVAL" in kinds
    _ask(engine, type="INJECT_EVENT", event_type="AFTERSHOCK", cell=[30, 20])
    for _ in range(5):
        engine.step()
    for mission in (engine.mission, engine.rival):
        assert any(e.type.value == "AFTERSHOCK" and e.origin.value == "operator_injected" for e in mission.events)
    end = _ask(engine, type="MISSION_END")
    assert any(isinstance(m, MissionStateMessage) and m.payload.phase == "ended" for m in end)


def test_a_question_slows_the_clock_to_normal():
    engine = Engine("F1", 5, "vile_parle_west", n_rollouts=16)
    engine.receive('{"type": "SIM_CONTROL", "action": "speed", "speed": 20}')
    assert engine.pace == 20.0
    engine.mission.escalations.active = object()  # type: ignore[assignment]
    assert engine.pace == 1.0
    engine.mission.escalations.active = None
    assert engine.pace == 20.0


def test_a_rival_that_cannot_run_here_is_refused_before_the_mission(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "ortools.constraint_solver.pywrapcp", None)  # As in a browser
    engine = Engine("F1", 5, "practice", n_rollouts=8)
    answers = _ask(engine, type="SIM_CONTROL", action="reset", family="F1", zone="practice", seed=5, rival="B3")
    assert any(isinstance(a, ErrorMessage) and "OR-Tools" in a.model_dump_json() for a in answers)
    assert engine.rival is None
