"""The safety shield and the escalation manager."""

import math

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from samanvay.core.belief import BeliefState
from samanvay.core.constants import PLUME_NO_FLY_THRESHOLD
from samanvay.core.energy import reserve_at
from samanvay.core.grid import straight_cells
from samanvay.core.models import (
    AgentState,
    DecisionClassification,
    Forecast,
    ForecastCandidate,
    PriorityClass,
    Task,
    TaskType,
)
from samanvay.w5.escalation import EscalationManager, default_option
from samanvay.w5.shield import SafetyShield, on_pad

cells = st.tuples(st.integers(0, 63), st.integers(0, 47))


def _belief(**agents: AgentState) -> BeliefState:
    belief = BeliefState(plume_source=None, wind_mps=0.0)
    belief.agents = {a.id: a for a in agents.values()}
    return belief


def _agent(
    aid: str = "scout-1", kind: str = "scout_drone", pos: tuple[int, int] = (20, 20), **kw: object
) -> AgentState:
    return AgentState(id=aid, type=kind, pos=pos, alt_band=kw.pop("band", 2), **kw)  # type: ignore[arg-type]


def test_i1_holds_a_drone_before_smoke_and_says_when_it_would_arrive() -> None:
    agent = _agent()
    belief = _belief(a=agent)
    belief.known_plume[20, 30] = 1.0
    found = SafetyShield(belief).check_route(agent, straight_cells((20, 20), (40, 20)))
    assert found is not None and (found.invariant, found.action) == ("I1", "hold")
    assert found.hazard is not None and found.hazard >= PLUME_NO_FLY_THRESHOLD
    assert found.lead_s == pytest.approx(100 / 8.0, abs=1.5)


def test_i1_sees_smoke_that_has_not_arrived_yet() -> None:
    agent = _agent(pos=(36, 22))
    belief = _belief(a=agent)
    belief.plume_source, belief.wind_deg, belief.wind_mps = (30, 22), 270.0, 8.0
    shield = SafetyShield(belief)
    assert belief.known_plume.max() == 0.0
    assert shield.hazard_at((32, 22), 60.0) >= PLUME_NO_FLY_THRESHOLD


def test_i1_pulls_a_drone_out_of_smoke_that_closed_over_it() -> None:
    agent = _agent()
    belief = _belief(a=agent)
    belief.known_plume[15:26, 15:26] = 0.9
    shield = SafetyShield(belief)
    found = shield.check_route(agent, [])
    assert found is not None and found.action == "retreat" and found.retreat_to is not None
    assert shield.hazard_at(found.retreat_to, 0.0) < PLUME_NO_FLY_THRESHOLD


def test_i1_does_not_stop_a_rover() -> None:
    rover = _agent("rover-1", "ground_rover", band=0)
    belief = _belief(a=rover)
    belief.known_plume[:] = 0.9
    assert SafetyShield(belief).check_route(rover, straight_cells((20, 20), (24, 20))) is None


def test_i2_sends_home_a_drone_that_could_not_get_back_later() -> None:
    pos = (40, 40)
    agent = _agent(pos=pos, battery=reserve_at("scout_drone", pos) + 0.002)
    found = SafetyShield(_belief(a=agent)).check_route(agent, straight_cells(pos, (60, 47)))
    assert found is not None and (found.invariant, found.action) == ("I2", "return")
    assert SafetyShield(_belief(a=agent)).check_route(agent, straight_cells(pos, (2, 2)), homing=True) is None


def test_i3_keeps_agents_out_of_a_closed_zone_but_lets_them_leave() -> None:
    agent = _agent()
    belief = _belief(a=agent)
    belief.no_fly[:, 25:30] = True
    found = SafetyShield(belief).check_route(agent, straight_cells((20, 20), (40, 20)))
    assert found is not None and (found.invariant, found.cell) == ("I3", (25, 20))
    inside = _agent(pos=(27, 20))
    assert SafetyShield(belief).check_route(inside, straight_cells((27, 20), (20, 20))) is None


def test_i4_holds_the_drone_with_the_less_important_job() -> None:
    a, b = _agent("scout-1"), _agent("scout-2", pos=(21, 20))
    found = SafetyShield(_belief(a=a, b=b)).check_separation({"scout-1": 3, "scout-2": 1})
    assert [(v.invariant, v.agent_id, v.other) for v in found] == [("I4", "scout-1", "scout-2")]
    apart = _agent("scout-2", pos=(21, 20), band=3)
    assert SafetyShield(_belief(a=a, b=apart)).check_separation() == []


def test_i5_refuses_work_an_agent_is_not_equipped_for() -> None:
    task = Task(id="d", type=TaskType.DELIVER, priority_class=PriorityClass.P1, location=(5, 5), requires=["deliver"])
    found = SafetyShield.check_task(_agent(), task)
    assert found is not None and found.invariant == "I5"
    assert SafetyShield.check_task(_agent("cargo-1", "cargo_drone"), task) is None


def test_i6_stops_a_rover_before_rubble() -> None:
    rover = _agent("rover-1", "ground_rover", band=0)
    belief = _belief(a=rover)
    belief.set_terrain((23, 20), "rubble")
    found = SafetyShield(belief).check_route(rover, straight_cells((20, 20), (26, 20)))
    assert found is not None and (found.invariant, found.cell) == ("I6", (23, 20))


@settings(max_examples=80, deadline=None)
@given(cells, cells, cells, st.floats(0, 360), st.floats(0, 8), st.integers(0, 1000))
def test_no_accepted_route_enters_forbidden_ground(
    start: tuple[int, int],
    goal: tuple[int, int],
    source: tuple[int, int],
    wind_deg: float,
    wind_mps: float,
    seed: int,
) -> None:
    """Whatever the map, a route the shield passes in full is clear of smoke and closed zones."""
    agent = _agent(pos=start)
    belief = _belief(a=agent)
    rng = np.random.default_rng(seed)
    belief.plume_source, belief.wind_deg, belief.wind_mps = source, wind_deg, wind_mps
    belief.known_plume = np.where(rng.random((48, 64)) < 0.02, 0.95, 0.0)
    belief.no_fly = rng.random((48, 64)) < 0.01
    shield = SafetyShield(belief)
    route = straight_cells(start, goal)
    if shield.check_route(agent, route, homing=True, horizon_s=math.inf) is None:
        entered = [c for c in route if c != start and not belief.no_fly[start[1], start[0]]]
        assert not any(belief.no_fly[y, x] for x, y in entered)
        assert all(belief.known_plume[y, x] < PLUME_NO_FLY_THRESHOLD for x, y in route[1:] if not on_pad((x, y)))


# ------------------------------------------------------------------ escalation


def _option(name: str, aid: float, loss: float, p1: float) -> ForecastCandidate:
    return ForecastCandidate(plan_id=name, esa_mean=aid, esa_ci95=(aid, aid), p_agent_loss=loss, p_p1_fail=p1)


def test_the_default_is_the_safest_plan_that_keeps_the_rescues() -> None:
    risky, safe, useless = _option("r", 3, 0.2, 0.0), _option("s", 2, 0.02, 0.1), _option("u", 0, 0.0, 0.9)
    assert default_option([risky, safe, useless], 0.3) == "s"
    assert default_option([_option("x", 1, 0.0, 0.8), _option("y", 1, 0.5, 0.5)], 0.3) == "y"


def _forecast() -> Forecast:
    return Forecast(
        epoch=1,
        t=100.0,
        crn_seed=1,
        candidates=[_option("a", 3, 0.2, 0.0), _option("b", 2, 0.0, 0.0), _option("c", 0, 0.5, 0.9)],
        classification=DecisionClassification.VALUE,
        front=["a", "b"],
        reason="trade_off",
    )


def test_a_question_has_a_deadline_a_default_and_a_rate_limit() -> None:
    manager = EscalationManager(timeout_s=45.0, min_interval_s=60.0)
    question = manager.open(100.0, _forecast(), "why", {}, 0.3)
    assert [o.id for o in question.options] == ["a", "b"] and question.default_option_id == "b"
    assert not manager.may_open(101.0)
    assert manager.tick(144.0) is None
    answer = manager.tick(145.0)
    assert answer is not None and (answer.option, answer.timed_out, answer.response_s) == ("b", True, 45.0)
    assert not manager.may_open(159.0) and manager.may_open(160.0)


def test_only_an_open_question_can_be_answered_and_only_with_its_options() -> None:
    manager = EscalationManager()
    question = manager.open(0.0, _forecast(), "why", {}, 0.3)
    with pytest.raises(ValueError, match="not one of the options"):
        manager.respond(question.escalation_id, "c", 5.0)
    assert manager.respond(question.escalation_id, "a", 12.0).response_s == 12.0
    with pytest.raises(ValueError, match="no longer open"):
        manager.respond(question.escalation_id, "a", 13.0)
