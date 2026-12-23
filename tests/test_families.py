"""Floods, fires, nights, custom fleets and declared agent types."""

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from pydantic import ValidationError

from samanvay.core.constants import GRID_HEIGHT, GRID_WIDTH
from samanvay.core.models import EventType, TaskType
from samanvay.core.registry import INSPECTION_CRAWLER, STANDARD_AGENT_TYPES, AgentTypeDeclaration, sensor_for
from samanvay.core.setup import FAMILIES, MissionSetup, Stress
from samanvay.run.baselines import PLANNERS, make_mission
from samanvay.run.mission import Mission
from samanvay.sim.scenario_generator import generate_scenario

OBJECTIVE = "Assess the whole area, then search sectors B and C, deliver medkits, keep everyone in contact."


def _start(mission: Mission, seconds: int) -> Mission:
    mission.submit(OBJECTIVE)
    mission.confirm()
    for _ in range(seconds):
        mission.step()
    return mission


@pytest.mark.parametrize("family", FAMILIES)
@pytest.mark.parametrize("zone", ["practice", "vile_parle_west", "bandra"])
def test_every_family_builds_in_a_zone(family: str, zone: str) -> None:
    manifest, truth = generate_scenario(family, 3, zone=zone)
    assert manifest.family == family
    assert 1 <= len(truth.survivors) <= 12
    assert all(truth.base_terrain[s.cell[1]][s.cell[0]] != "water" for s in truth.survivors.values())


def test_a_flood_covers_streets_and_keeps_rising() -> None:
    manifest, truth = generate_scenario("F2", 4)
    before = np.array(truth.realized_terrain) == "water"
    rises = [e for e in manifest.scheduled_events if e.type == EventType.FLOOD_RISE]
    assert before.sum() > 50
    assert [len(e.cells) > 0 for e in rises] == [True, True]
    assert not any(before[y, x] for e in rises for x, y in e.cells)
    assert truth.plume_source is None
    # The picture the control room starts from is close, not exact.
    public = np.array(truth.base_terrain) == "water"
    assert 0 < (public ^ before).sum() < before.sum()


def test_the_control_room_is_not_told_where_the_water_went() -> None:
    mission = _start(Mission("F2", 4), 0)
    while mission.belief.t < 600.0:
        mission.step()
    event = next(e for e in mission.events if e.type == EventType.FLOOD_RISE)
    assert event.data == {}


def test_a_fire_burns_harder_and_its_wind_turns() -> None:
    quake, _ = generate_scenario("F1", 4)
    fire, _ = generate_scenario("F3", 4)
    assert fire.plume.strength > quake.plume.strength
    winds = [e for e in fire.scheduled_events if e.type == EventType.WEATHER_CHANGE]
    assert len(winds) >= 6
    assert not any(e.type == EventType.AFTERSHOCK for e in fire.scheduled_events)


def test_at_night_agents_see_less_and_reach_less_far() -> None:
    mission = Mission("F4", 4)
    scout = mission.belief.agents["scout-1"].type
    day, night = sensor_for("scout_drone", False), sensor_for(scout, False)
    assert day is not None and night is not None
    assert night.p_detect < day.p_detect
    assert STANDARD_AGENT_TYPES[scout].radio_range_m < STANDARD_AGENT_TYPES["scout_drone"].radio_range_m


def test_the_crawler_gets_checks_without_any_planner_change() -> None:
    fleet = ["scout_drone", "inspection_crawler", "cargo_drone", "relay_drone"]
    mission = _start(Mission("F3", 5, "vile_parle_west", MissionSetup(fleet=fleet, declared=[INSPECTION_CRAWLER])), 0)
    given_to: set[TaskType] = set()
    while mission.belief.t < 1500.0 and not given_to:
        mission.step()
        given_to |= {mission.belief.tasks[t].type for t in mission.dispatch.queues["crawler-1"]}
    assert given_to == {TaskType.VERIFY}


@pytest.mark.parametrize(
    "change",
    [
        {"id": "scout_drone"},
        {"skills": ["relay"]},
        {"skills": ["deliver"]},
        {"sensor": None},
        {"crosses": ["road"]},
    ],
)
def test_contradictory_declarations_are_refused(change: dict[str, object]) -> None:
    declaration = AgentTypeDeclaration(**{**INSPECTION_CRAWLER.model_dump(), **change})
    with pytest.raises(ValidationError):
        MissionSetup(declared=[declaration])


@pytest.mark.parametrize(
    "setup",
    [
        {"fleet": ["cargo_drone"]},
        {"fleet": ["scout_drone", "teleporter"]},
        {"fleet": ["scout_drone", "relay_drone", "relay_drone"]},
        {"centre": (3, 3)},
        {"centre": (90, 3)},
        {"fleet": ["scout_drone"], "script": "import os"},
    ],
)
def test_impossible_setups_are_refused(setup: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        MissionSetup(**setup)


@settings(max_examples=15, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(
    family=st.sampled_from(sorted(FAMILIES)),
    seed=st.integers(0, 49),
    centre=st.tuples(st.integers(14, GRID_WIDTH - 1), st.integers(14, GRID_HEIGHT - 1)),
    wind=st.tuples(st.floats(0, 359), st.floats(0, 12)),
    extra=st.lists(st.sampled_from(["scout_drone", "cargo_drone", "ground_rover"]), max_size=6),
    relay=st.booleans(),
)
def test_any_valid_setup_runs(
    family: str, seed: int, centre: tuple[int, int], wind: tuple[float, float], extra: list[str], relay: bool
) -> None:
    fleet = ["scout_drone", *extra, *(["relay_drone"] if relay else [])]
    setup = MissionSetup(centre=centre, wind_deg=wind[0], wind_mps=wind[1], fleet=fleet)
    mission = _start(Mission(family, seed, setup=setup), 90)
    assert len(mission.belief.agents) == len(fleet)


@pytest.mark.parametrize("planner", PLANNERS)
def test_every_planner_finds_people(planner: str) -> None:
    if planner == "B3":
        pytest.importorskip("ortools")
    mission = _start(make_mission(planner, "F1", 5, "vile_parle_west"), 700)
    assert any(o.t_aided is not None for o in mission.end())
    assert mission.planner == planner
    asks = planner in ("S", "E-thr", "E-util")
    assert (mission.forecast is not None) == asks


def test_stress_changes_the_world_and_not_the_belief() -> None:
    plain = _start(Mission("F1", 5), 120)
    hard = _start(Mission("F1", 5, setup=MissionSetup(stress=Stress(drain=2.0))), 120)
    assert hard.belief.agents["scout-1"].battery < plain.belief.agents["scout-1"].battery
    assert hard.belief.agents["scout-1"].drain_rate_est == plain.belief.agents["scout-1"].drain_rate_est
