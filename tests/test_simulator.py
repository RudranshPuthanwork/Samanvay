"""The simulated world and the agents' onboard rules."""

import math

import numpy as np
import pytest

from samanvay.core.constants import CELL_METERS
from samanvay.core.grid import Router, straight_cells
from samanvay.core.messages import PlanUpload
from samanvay.core.models import EventOrigin, EventType, Leg
from samanvay.core.registry import STANDARD_AGENT_TYPES
from samanvay.sim.simulator import Simulator


def _open_router() -> Router:
    return Router(np.ones((48, 64), dtype=bool))


def _plan(*legs: Leg, silence: float = 1e9, version: int = 1) -> PlanUpload:
    return PlanUpload(version, legs, _open_router(), silence)


def _run(sim: Simulator, seconds: int) -> list:  # type: ignore[type-arg]
    return [message for _ in range(seconds) for message in sim.step().messages]


def test_agents_never_move_faster_than_they_can() -> None:
    sim = Simulator.create("F1", 3)
    route = straight_cells((1, 2), (1, 40))
    assert sim.send_plan("scout-1", _plan(Leg(task_id="x", kind="GOTO", waypoints=route)))
    last = sim._truth.agents["scout-1"].pos
    top = STANDARD_AGENT_TYPES["scout_drone"].speed_mps + 2.0  # Wind helps by at most a quarter of 8 m/s
    for _ in range(60):
        sim.step()
        now = sim._truth.agents["scout-1"].pos
        assert math.dist(last, now) * CELL_METERS <= top + 1e-6
        last = now
    assert last == (1.0, 40.0)


def test_flying_uses_battery_and_the_pad_restores_it() -> None:
    sim = Simulator.create("F1", 3)
    out = straight_cells((1, 2), (1, 30))
    legs = (
        Leg(task_id="x", kind="GOTO", waypoints=out),
        Leg(task_id="rtb", kind="RTB", waypoints=straight_cells((1, 30), (2, 2)), dwell_s=20.0),
    )
    sim.send_plan("scout-1", _plan(*legs))
    agent = sim._truth.agents["scout-1"]
    levels = []
    for _ in range(150):
        sim.step()
        levels.append(agent.battery)
    assert min(levels) < 0.97
    assert agent.battery == 1.0


def test_smoke_moves_and_scheduled_events_fire_once() -> None:
    sim = Simulator.create("F1", 42)
    fired, smoke = [], []
    for _ in range(470):
        report = sim.step()
        fired += [(e.type, report.t) for e in report.events if e.origin == EventOrigin.SCHEDULED]
        if report.smoke is not None:
            smoke.append(report.smoke)
    assert fired == [(EventType.AFTERSHOCK, 300.0), (EventType.WEATHER_CHANGE, 450.0)]
    assert len(smoke) == 47
    assert not np.array_equal(smoke[10], smoke[40])


def test_a_silent_agent_buffers_what_it_sees_and_tells_later() -> None:
    sim = Simulator.create("F1", 42)
    sim.send_plan("scout-1", _plan(Leg(task_id="x", kind="GOTO", waypoints=straight_cells((1, 2), (1, 30)))))
    sim.step()
    sim.inject(EventType.COMMS_LOSS, {"agent_id": "scout-1", "duration_s": 20.0}, EventOrigin.OPERATOR_INJECTED)
    quiet = [m for _ in range(18) for m in sim.step().messages if m.sender == "scout-1"]
    assert quiet == []
    assert not sim.send_plan("scout-1", _plan(version=2)), "a silent agent cannot receive a plan"
    late = [m for m in _run(sim, 5) if m.sender == "scout-1"]
    first = next(m for m in late if m.type == "TELEMETRY")
    # Coalesced telemetry keeps every observation made in the dark.
    assert first.created_t <= 3.0 and len(first.data["looks"]) > 50


def test_a_long_silence_brings_the_agent_home() -> None:
    sim = Simulator.create("F1", 42)
    leg = Leg(task_id="x", kind="GOTO", waypoints=straight_cells((1, 2), (1, 20)), dwell_s=900.0)
    sim.send_plan("scout-1", _plan(leg, silence=30.0))
    _run(sim, 20)
    sim.inject(EventType.COMMS_LOSS, {"agent_id": "scout-1", "duration_s": 300.0}, EventOrigin.OPERATOR_INJECTED)
    _run(sim, 80)
    assert sim._truth.agents["scout-1"].cell == (2, 2)


def test_a_low_battery_brings_the_agent_home() -> None:
    sim = Simulator.create("F1", 42)
    agent = sim._truth.agents["scout-1"]
    leg = Leg(task_id="x", kind="GOTO", waypoints=straight_cells((1, 2), (1, 40)), dwell_s=5000.0)
    sim.send_plan("scout-1", _plan(leg))
    _run(sim, 60)
    agent.battery = 0.12
    _run(sim, 140)
    assert not agent.lost
    assert agent.cell == (2, 2) and agent.battery > 0.12


def test_a_delivery_aids_a_real_survivor_once() -> None:
    sim = Simulator.create("F1", 42)
    survivor = min(sim._truth.survivors.values(), key=lambda s: math.dist(s.cell, (2, 3)))  # In radio range
    route = straight_cells((2, 3), survivor.cell)
    leg = Leg(task_id="d", kind="DELIVER", waypoints=route, dwell_s=20.0, target=survivor.cell)
    sim.send_plan("cargo-1", _plan(leg))
    done = [m for m in _run(sim, 200) if m.type == "TASK_DONE"]
    assert [m.data["outcome"] for m in done] == ["aided"]
    assert survivor.aided_by == "cargo-1"
    assert sim._truth.agents["cargo-1"].kits == 0


def test_a_delivery_to_an_empty_cell_finds_nobody() -> None:
    sim = Simulator.create("F1", 42)
    leg = Leg(task_id="d", kind="DELIVER", waypoints=straight_cells((2, 3), (7, 7)), dwell_s=20.0, target=(7, 7))
    sim.send_plan("cargo-1", _plan(leg))
    done = [m for m in _run(sim, 60) if m.type == "TASK_DONE"]
    assert done[0].data["outcome"] == "not_found"
    assert sim._truth.agents["cargo-1"].kits == 1


def test_a_rover_stops_at_rubble_and_finds_another_way() -> None:
    sim = Simulator.create("F1", 42)
    sim._truth.realized_terrain[8][8] = "rubble"
    route = [(3, 2), *straight_cells((4, 3), (8, 7))[1:], (8, 8), (8, 9)]
    sim.send_plan("rover-1", _plan(Leg(task_id="x", kind="GOTO", waypoints=route)))
    messages = _run(sim, 150)
    blocked = [m for m in messages if m.type == "BLOCKAGE"]
    assert blocked and blocked[0].data == {"cell": (8, 8), "kind": "rubble", "task_id": "x", "detour": True}
    assert sim._truth.agents["rover-1"].cell == (8, 9)


def test_dense_smoke_destroys_a_drone_that_is_forced_into_it() -> None:
    sim = Simulator.create("F1", 42)
    _run(sim, 200)
    agent = sim._truth.agents["scout-1"]
    agent.pos = (32.0, 22.0)
    _run(sim, 2)
    assert agent.lost


def test_equal_seeds_and_plans_give_equal_worlds() -> None:
    def trail() -> list[object]:
        sim = Simulator.create("F1", 9)
        sim.send_plan("scout-1", _plan(Leg(task_id="x", kind="GOTO", waypoints=straight_cells((1, 2), (30, 40)))))
        return [(m.type, m.sender, m.created_t, str(m.data)) for m in _run(sim, 120)]

    assert trail() == trail()


def test_the_truth_is_released_only_by_ending_the_mission() -> None:
    sim = Simulator.create("F1", 42)
    assert len(sim.debrief()) == 7
    with pytest.raises(RuntimeError):
        sim.step()
