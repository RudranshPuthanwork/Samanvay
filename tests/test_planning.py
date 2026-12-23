"""Mission grammar, search tasks, auction, schedules, leases, the base link and the relay."""

import itertools

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from samanvay.core.belief import BeliefState
from samanvay.core.constants import LEASE_MARGIN_S, MESSAGES_PER_TICK
from samanvay.core.messages import AgentMessage
from samanvay.core.models import AgentState, Lease, PriorityClass, Task, TaskType, ValueModel
from samanvay.core.plans import AgentStart
from samanvay.core.registry import STANDARD_AGENT_TYPES
from samanvay.sim.simulator import Simulator
from samanvay.w1.grammar import parse_mission_objective
from samanvay.w2.candidates import PlanBuilder
from samanvay.w2.search import SECTOR_BOUNDS, generate_search_tasks, sweep_path
from samanvay.w2.value import compute_survivor_value
from samanvay.w3.leases import LeaseManager, lease_expiry
from samanvay.w3.queue import CommsQueue
from samanvay.w3.relay import place_relay

# ---------------------------------------------------------------------- W1


def test_the_demo_objective_becomes_three_phases() -> None:
    result = parse_mission_objective(
        "Assess the whole area, then search sectors B and C, deliver medkits to anyone found, "
        "keep everyone in contact, avoid the smoke."
    )
    assert result.spec is not None
    assert [(p.asr, p.sectors) for p in result.spec.phases] == [(1, []), (2, ["B", "C"]), (3, [])]
    assert {c.type for c in result.spec.constraints} == {"comms", "avoid"}
    assert result.unparsed == [] and len(result.phase_lines) == 5


@pytest.mark.parametrize(
    "text", ["Attack sector B", "track the suspects in sector A", "Search sector A and arrest anyone found"]
)
def test_objectives_outside_search_and_rescue_are_refused(text: str) -> None:
    result = parse_mission_objective(text)
    assert result.spec is None and result.refusal


@pytest.mark.parametrize("text", ["", "make tea", "search sector F"])
def test_nothing_launches_from_an_objective_that_makes_no_sense(text: str) -> None:
    assert parse_mission_objective(text).spec is None


def test_words_are_matched_whole_and_leftovers_are_handed_back() -> None:
    result = parse_mission_objective("Search sector D near the old school, finally wallet")
    assert result.spec is not None
    assert result.spec.phases[0].sectors == ["D"]
    assert "near the old school" in result.unparsed
    assert not any(p.asr == 1 for p in result.spec.phases), "'finally' and 'wallet' contain 'all'"


# ---------------------------------------------------------------------- W2


@pytest.mark.parametrize(("low_pass", "radius"), [(False, 2), (True, 1)])
def test_a_sweep_brings_every_cell_of_its_block_into_view(low_pass: bool, radius: int) -> None:
    path = sweep_path(8, 12, low_pass)
    for a, b in itertools.pairwise(path):
        assert max(abs(a[0] - b[0]), abs(a[1] - b[1])) == 1
    seen = {(x + dx, y + dy) for x, y in path for dx in range(-radius, radius + 1) for dy in range(-radius, radius + 1)}
    assert {(x, y) for x in range(8, 16) for y in range(12, 24)} <= seen


def test_search_tasks_tile_the_map_in_blocks_of_at_most_120_cells() -> None:
    tasks = generate_search_tasks(list(SECTOR_BOUNDS), 1)
    covered = [c for t in tasks for c in t.cells]
    assert len(covered) == len(set(covered)) == 64 * 48
    assert max(len(t.cells) for t in tasks) <= 120


def test_value_falls_with_time_and_faster_for_the_critical() -> None:
    assert compute_survivor_value("critical", 1.0, 0.0) == 3.0
    ratio = {
        u: compute_survivor_value(u, 1.0, 1200.0) / compute_survivor_value(u, 1.0, 0.0) for u in ("critical", "stable")
    }
    assert ratio["critical"] == pytest.approx(np.exp(-1.0))
    assert ratio["stable"] > 0.85


def _world(seed: int, rescues: int) -> tuple[BeliefState, dict[str, AgentStart]]:
    """A belief with random smoke, batteries, rescues and checks."""
    rng = np.random.default_rng(seed)
    belief = Simulator.create("F1", seed % 50).initial_belief()
    belief.known_plume[10:20, 25:40] = rng.random() * 0.9
    for task in generate_search_tasks(["A", "C"], 1):
        belief.tasks[task.id] = task
    for i in range(rescues):
        cell = (int(rng.integers(0, 64)), int(rng.integers(0, 48)))
        rescue = bool(rng.random() < 0.6)
        belief.tasks[f"t{i}"] = Task(
            id=f"t{i}",
            type=TaskType.DELIVER if rescue else TaskType.VERIFY,
            priority_class=PriorityClass.P1 if rescue else PriorityClass.P2,
            location=cell,
            requires=["deliver" if rescue else "verify"],
            value_model=ValueModel(urgency="serious", p_real=0.9),
        )
    starts = {
        a.id: AgentStart(a.id, a.type, a.pos, float(rng.uniform(0.3, 1.0)), a.payload.kits, 0.0)
        for a in belief.agents.values()
        if a.id != "relay-1"
    }
    return belief, starts


@settings(max_examples=25, deadline=None)
@given(st.integers(0, 10_000), st.integers(0, 6))
def test_every_allocation_respects_the_hard_constraints(seed: int, rescues: int) -> None:
    belief, starts = _world(seed, rescues)
    plan = PlanBuilder(belief, starts).repair({}, {}, set())
    given_out = [t for q in plan.queues.values() for t in q]
    assert len(given_out) == len(set(given_out)), "a task went to two agents"
    for aid, queue in plan.queues.items():
        spec, schedule = STANDARD_AGENT_TYPES[starts[aid].type], plan.schedules[aid]
        assert all(set(belief.tasks[t].requires) <= spec.capabilities for t in queue)
        assert list(schedule.done_t) == queue
        assert max(schedule.charge) < starts[aid].battery, "the battery would run out"
        if queue:
            assert schedule.legs[-1].kind == "RTB" and schedule.route[-1] == (2, 2)
        # Never more deliveries in a row than the agent has kits for.
        kits = starts[aid].kits
        for leg in schedule.legs:
            kits = spec.payload_capacity if leg.kind == "RTB" else kits - (leg.kind == "DELIVER")
            assert kits >= 0


def test_the_auction_places_rescues_before_search_and_reports_the_runner_up() -> None:
    belief, starts = _world(3, 0)
    belief.tasks["rescue"] = Task(
        id="rescue",
        type=TaskType.DELIVER,
        priority_class=PriorityClass.P1,
        location=(10, 10),
        requires=["deliver"],
        value_model=ValueModel(urgency="critical", p_real=0.95),
    )
    plan = PlanBuilder(belief, starts).repair({}, {}, set())
    first = plan.bids[0]
    assert first.task_id == "rescue"
    assert {first.agent_id, first.runner_up} == {"cargo-1", "rover-1"}
    assert first.runner_up_gain is not None and first.gain >= first.runner_up_gain


def test_repair_keeps_what_was_agreed() -> None:
    belief, starts = _world(4, 3)
    builder = PlanBuilder(belief, starts)
    before = builder.repair({}, {}, set()).queues
    belief.tasks["late"] = belief.tasks["t0"].model_copy(update={"id": "late", "location": (6, 20)})
    after = PlanBuilder(belief, starts).repair(before, {}, set()).queues
    for aid, queue in before.items():
        assert [t for t in after[aid] if t in queue] == queue


# ---------------------------------------------------------------------- W3


def test_a_lease_covers_a_two_sigma_late_arrival() -> None:
    assert lease_expiry("scout_drone", 100.0, 200.0) == pytest.approx(200.0 + 2 * 0.08 * 100.0 + LEASE_MARGIN_S)


def test_leases_run_down_and_expire() -> None:
    manager = LeaseManager()
    scout = AgentState(id="scout-1", type="scout_drone", pos=(0, 0))
    manager.renew(scout, 0.0, {"a": 10.0, "b": 100.0})
    assert manager.current(["a", "b"]) == Lease(task="a", expires_t=41.6)
    assert manager.expired("scout-1", 41.0) == []
    assert manager.expired("scout-1", 42.0) == ["a"]
    manager.release_agent("scout-1")
    assert manager.expiry("b") is None


def _message(kind: str, sender: str, t: float, look: int = 0) -> AgentMessage:
    data = {"looks": [(look, 0, False)], "terrain": []} if kind == "TELEMETRY" else {}
    return AgentMessage(f"{kind}-{sender}-{t}", sender, kind, t, data)  # type: ignore[arg-type]


def test_the_base_link_sends_the_most_urgent_first_and_starves_nothing() -> None:
    queue = CommsQueue()
    queue.enqueue(_message("TELEMETRY", "scout-1", 0.0))
    for i in range(3 * MESSAGES_PER_TICK):
        queue.enqueue(_message("DETECTION", f"s{i}", 0.0))
    assert [m.type for m in queue.dispatch(0.0)] == ["DETECTION"] * MESSAGES_PER_TICK
    for t in range(1, 400):  # A steady flood of fresh detections
        for i in range(MESSAGES_PER_TICK):
            queue.enqueue(_message("DETECTION", f"n{t}-{i}", float(t)))
        if any(m.type == "TELEMETRY" for m in queue.dispatch(float(t))):
            return
    pytest.fail("telemetry was starved")


def test_queued_telemetry_is_merged_without_losing_a_look() -> None:
    queue = CommsQueue()
    for t in range(5):
        queue.enqueue(_message("TELEMETRY", "scout-1", float(t), look=t))
    (only,) = queue.dispatch(5.0)
    assert [x for x, _, _ in only.data["looks"]] == [0, 1, 2, 3, 4]


def test_the_relay_goes_where_it_connects_a_distant_agent() -> None:
    far = np.tile([55.0, 10.0], (5, 1))
    allowed = np.ones((48, 64), dtype=bool)
    found = place_relay({"scout-1": far}, {"scout-1": "scout_drone"}, (3, 3), allowed)
    assert found is not None
    (x, y), coverage = found
    assert coverage == 1.0
    assert np.hypot(x - 2, y - 2) <= 40 and np.hypot(x - 55, y - 10) <= 30
