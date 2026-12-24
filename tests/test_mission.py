"""The mission loop end to end: what the brain does with what it is told."""

import itertools
import math
import random

import pytest
from conftest import Recorded, launch
from shapely.geometry import Point, Polygon

from samanvay.core.constants import CELL_METERS
from samanvay.core.models import EventOrigin, EventType, PolicyConfig, TaskStatus, TaskType
from samanvay.core.registry import STANDARD_AGENT_TYPES
from samanvay.run.mission import Mission, RequestError, covers

OPEN = (TaskStatus.PENDING, TaskStatus.ASSIGNED, TaskStatus.EXECUTING)


def test_survivors_are_found_by_looking_and_aided_by_travelling(long_run: Recorded) -> None:
    outcomes = long_run.mission.outcomes
    aided = [s for s in outcomes if s.t_aided is not None]
    assert aided, "nobody was helped in ten minutes"
    for s in aided:
        assert s.t_detected is not None and s.t_detected < s.t_aided
        type_id = {"cargo-1": "cargo_drone", "rover-1": "ground_rover"}[s.aided_by or ""]
        # Not even in a straight line with the wind behind it could it have been quicker.
        fastest = math.dist((2, 2), s.cell) * CELL_METERS / (STANDARD_AGENT_TYPES[type_id].speed_mps + 2.0)
        assert s.t_aided >= fastest


def test_no_agent_jumps_in_the_belief(long_run: Recorded) -> None:
    recorded = launch(seed=42)
    last: dict[str, tuple[float, float]] = {}
    for _ in range(90):
        recorded.mission.step()
        for a in recorded.mission.belief.agents.values():
            if a.id in last:
                assert math.dist(last[a.id], a.pos) <= 3.0
            last[a.id] = a.pos


def test_the_world_acts_on_its_own_and_says_so(long_run: Recorded) -> None:
    assert [e.t for e in long_run.seen(EventType.AFTERSHOCK) if e.origin == EventOrigin.SCHEDULED] == [300.0]
    assert [e.t for e in long_run.seen(EventType.WEATHER_CHANGE) if e.origin == EventOrigin.SCHEDULED] == [450.0]
    assert long_run.seen(EventType.DETECTION) and long_run.seen(EventType.SURVIVOR_AIDED)
    assert all(e.origin != EventOrigin.OPERATOR_INJECTED for e in long_run.events)


def test_forecasts_run_and_every_decision_is_logged_in_order(long_run: Recorded) -> None:
    assert len(long_run.forecasts) >= 5
    records = long_run.mission.log.records
    assert [r.t for r in records] == sorted(r.t for r in records)
    assert all(len(c.esa_samples) > 0 for f in long_run.forecasts for c in f.candidates)


def test_two_runs_of_one_seed_decide_the_same_things() -> None:
    chains = []
    for _ in range(2):
        recorded = launch(seed=5)
        recorded.run(120.0)
        chains.append(recorded.mission.log.last_hash)
    assert chains[0] == chains[1]


def test_nothing_starts_before_the_commander_confirms() -> None:
    mission = Mission("F1", 1)
    with pytest.raises(RequestError):
        mission.confirm()
    mission.submit("Search sector B")
    assert mission.phase != "running"
    with pytest.raises(RequestError):
        mission.command("scout-1", (5, 5))
    mission.confirm()
    assert mission.phase == "running"


def test_losing_an_agent_moves_its_work_to_others() -> None:
    recorded = launch(seed=42)
    recorded.run(40.0)
    mission = recorded.mission
    held = {t.id for t in mission.belief.tasks.values() if t.assigned_to == "scout-1"}
    assert held
    mission.inject(EventType.AGENT_FAILURE, EventOrigin.OPERATOR_INJECTED, agent_id="scout-1")
    recorded.run(140.0)
    assert mission.belief.agents["scout-1"].status in ("failed", "lost")
    assert all(mission.belief.tasks[t].assigned_to != "scout-1" for t in held if mission.belief.tasks[t].status in OPEN)
    assert [e.origin for e in recorded.seen(EventType.AGENT_FAILURE)] == [EventOrigin.OPERATOR_INJECTED]


def test_a_silent_agent_keeps_its_work_until_its_lease_runs_out() -> None:
    recorded = launch(seed=42)
    recorded.run(30.0)
    mission = recorded.mission
    lease = mission.belief.agents["scout-1"].lease
    assert lease is not None
    mission.inject(EventType.COMMS_LOSS, EventOrigin.OPERATOR_INJECTED, agent_id="scout-1", duration_s=60.0)
    recorded.run(45.0)
    assert mission.belief.tasks[lease.task].assigned_to == "scout-1"


def test_a_lone_drone_cannot_be_ordered_into_a_closed_zone() -> None:
    recorded = launch(seed=42)
    recorded.run(20.0)
    mission = recorded.mission
    mission.set_no_fly([(8, 28), (12, 28), (12, 32), (8, 32)])
    before = len(mission.log.records)
    assert mission.command("scout-1", (10, 30)) is False
    assert any("scout-1" in r.model_dump_json() for r in mission.log.records[before:])
    assert mission.command("scout-1", (4, 30)) is True


def test_work_cannot_be_given_to_an_agent_without_the_equipment() -> None:
    recorded = launch(seed=42)
    recorded.run(20.0)
    mission = recorded.mission
    search = next(t for t in mission.belief.tasks.values() if t.type == TaskType.SEARCH and t.status in OPEN)
    holder = search.assigned_to
    mission.assign(search.id, "cargo-1")
    assert mission.belief.tasks[search.id].assigned_to == holder
    assert "not equipped" in mission.log.records[-1].explanation


def test_the_policy_can_be_changed_and_is_logged() -> None:
    mission = launch(seed=42).mission
    mission.set_policy(PolicyConfig(exchange_rate_agent_loss_vs_esa=0.02))
    assert "polic" in mission.log.records[-1].explanation.lower()


def test_an_ended_mission_cannot_be_moved_on(long_run: Recorded) -> None:
    with pytest.raises((RequestError, RuntimeError)):
        long_run.mission.step()
    with pytest.raises(RequestError):
        long_run.mission.inject(EventType.AFTERSHOCK, cell=(20, 20))


def test_a_closed_zone_is_the_shape_that_was_drawn() -> None:
    """The browser has no shapely, so the rule is written out.

    A plain outline gives the same cells as shapely. One that crosses itself never leaves a cell
    open that the former rule, shapely's ``buffer(0)``, closed.
    """
    rng = random.Random(3)
    grid = list(itertools.product(range(14), range(14)))
    crossed = 0
    for _ in range(400):
        corners = [(rng.randrange(14), rng.randrange(14)) for _ in range(rng.choice([3, 4, 5, 7]))]
        shape = Polygon(corners)
        former = shape.buffer(0)
        closed = {cell for cell in grid if covers(corners, cell)}
        expected = {cell for cell in grid if former.intersects(Point(cell))}
        crossed += not shape.is_valid
        assert closed == expected if shape.is_valid else closed >= expected, corners
    assert crossed > 100
    assert not covers([(1, 1), (3, 3), (5, 5)], (3, 3))


def test_an_outline_that_crosses_itself_closes_all_it_goes_round() -> None:
    eight = [(0, 0), (8, 8), (8, 0), (0, 8)]
    assert covers(eight, (1, 4)) and covers(eight, (7, 4))
    assert not covers(eight, (4, 1)) and not covers(eight, (4, 7))
    star = [(10, 0), (16, 18), (0, 7), (20, 7), (4, 18)]
    assert covers(star, (10, 10)), "the middle of a star"
