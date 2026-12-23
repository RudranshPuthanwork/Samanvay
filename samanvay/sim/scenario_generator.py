"""Scenario generator (W0 Scenario Lab, Spec 6.1).

Builds a reproducible disaster: the public manifest and the hidden ground truth. Four
families exist, each with its own physics: an earthquake, a flood whose water rises, an
industrial fire in a turning wind, and an earthquake at night with weak radio. What is
public about each one is in ``core.setup``.
"""

import math

import numpy as np
from numpy.typing import NDArray

from samanvay.core.belief import FloatGrid, expected_intensity
from samanvay.core.constants import (
    AFTERSHOCK_MEAN_INTERVAL_S,
    AGENT_FAULT_PER_MIN,
    BASE_COORDINATES,
    COLLAPSE_I50,
    COLLAPSE_K,
    DAMAGED_INTENSITY,
    GRID_HEIGHT,
    GRID_WIDTH,
    LINK_DROP_DURATION_S,
    LINK_DROP_MEAN_INTERVAL_S,
    MAX_SURVIVORS,
    MISSION_DURATION_S,
    QUAKE_NOISE_SIGMA,
    RUBBLE_SPILL_P,
    SURVIVOR_WEIGHTS,
    SURVIVORS_PER_COLLAPSE,
    URGENCY_PRIOR,
)
from samanvay.core.models import (
    EventType,
    MapManifest,
    PlumeManifest,
    QuakeManifest,
    ScenarioManifest,
    ScheduledEventManifest,
    SurvivorManifest,
)
from samanvay.core.registry import STANDARD_AGENT_TYPES
from samanvay.core.setup import FAMILIES, MissionSetup, staging_pads
from samanvay.core.truth import AgentTruth, SurvivorTruth, TruthWorld
from samanvay.core.zones import PRACTICE, ZONES, mapped_terrain

FLOOD_LEVELS = (0.50, 0.42, 0.36)  # Ground lower than this is under water at 0, 10 and 20 min [ASSUMPTION]
FLOOD_RISES_S = (600.0, 1200.0)
FIRE_WIND_SHIFT_S = 240.0


def synthetic_terrain() -> list[list[str]]:
    """Street grid with a block of buildings in each square, and the base in the corner."""
    terrain = [["open"] * GRID_WIDTH for _ in range(GRID_HEIGHT)]
    for y in range(GRID_HEIGHT):
        for x in range(GRID_WIDTH):
            if x % 8 == 0 or y % 8 == 0:
                terrain[y][x] = "road"
            elif 2 <= x % 8 <= 5 and 2 <= y % 8 <= 5 and not (x < 8 and y < 8):
                terrain[y][x] = "building"
    terrain[BASE_COORDINATES[1]][BASE_COORDINATES[0]] = "base"
    return terrain


def _poisson_times(rng: np.random.Generator, mean_interval: float, horizon: float) -> list[float]:
    times: list[float] = []
    t = float(rng.exponential(mean_interval))
    while t < horizon:
        times.append(round(t, 1))
        t += float(rng.exponential(mean_interval))
    return times


def _stochastic_events(
    rng: np.random.Generator,
    buildings: list[tuple[int, int]],
    agent_ids: list[str],
    aftershocks: bool,
    drop_rate: float,
) -> list[ScheduledEventManifest]:
    """Draw every random disruption up front, so all policies on a seed face the same ones."""
    events: list[ScheduledEventManifest] = []
    for t in _poisson_times(rng, AFTERSHOCK_MEAN_INTERVAL_S, MISSION_DURATION_S) if aftershocks else ():
        centre = buildings[int(rng.integers(len(buildings)))]
        events.append(ScheduledEventManifest(t=t, type=EventType.AFTERSHOCK, params={"cell": centre}))
    for agent_id in agent_ids:
        for t in _poisson_times(rng, LINK_DROP_MEAN_INTERVAL_S / drop_rate, MISSION_DURATION_S) if drop_rate else ():
            duration = round(float(rng.uniform(*LINK_DROP_DURATION_S)), 1)
            events.append(
                ScheduledEventManifest(
                    t=t, type=EventType.COMMS_LOSS, params={"agent_id": agent_id, "duration_s": duration}
                )
            )
        for t in _poisson_times(rng, 60.0 / AGENT_FAULT_PER_MIN, MISSION_DURATION_S)[:1]:
            events.append(ScheduledEventManifest(t=t, type=EventType.AGENT_FAILURE, params={"agent_id": agent_id}))
    return sorted(events, key=lambda e: (e.t, e.type.value))


def _ground_near(terrain: list[list[str]], cells: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Each cell itself where it is street or open ground, else the closest unused one that is."""
    free = [(x, y) for y, row in enumerate(terrain) for x, kind in enumerate(row) if kind in ("road", "open")]
    found: list[tuple[int, int]] = []
    for x, y in cells:
        best = min((c for c in free if c not in found), key=lambda c: ((c[0] - x) ** 2 + (c[1] - y) ** 2, c))
        found.append(best)
    return found


def _smooth(field: FloatGrid, sigma: float) -> FloatGrid:
    """Gaussian smoothing, with the map mirrored at its edges."""
    radius = round(4.0 * sigma)
    weights = np.exp(-0.5 * (np.arange(-radius, radius + 1) / sigma) ** 2)
    weights /= weights.sum()
    wide = np.pad(field, radius, mode="symmetric")
    rows = sum(w * wide[:, i : i + field.shape[1]] for i, w in enumerate(weights))
    return np.asarray(sum(w * rows[i : i + field.shape[0]] for i, w in enumerate(weights)), dtype=np.float64)


def _shake(
    rng: np.random.Generator, base: list[list[str]], falls: NDArray[np.bool_]
) -> tuple[list[list[str]], set[tuple[int, int]]]:
    """Buildings that fall, and the rubble they spill towards the street."""
    realized = [row[:] for row in base]
    collapsed = {(int(x), int(y)) for y, x in np.argwhere(falls)}
    for x, y in sorted(collapsed):
        realized[y][x] = "rubble"
        # Blocks stand one cell back from the street, so rubble can cross the verge to the road.
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            if rng.random() >= RUBBLE_SPILL_P:
                continue
            for reach in (1, 2):
                rx, ry = x + dx * reach, y + dy * reach
                if not (0 <= rx < GRID_WIDTH and 0 <= ry < GRID_HEIGHT):
                    break
                if base[ry][rx] == "building":
                    break
                if base[ry][rx] in ("road", "open"):
                    realized[ry][rx] = "rubble"
                if base[ry][rx] == "road":
                    break
    return realized, collapsed


def _under_water(terrain: list[list[str]], depth: FloatGrid, level: float) -> list[tuple[int, int]]:
    """Streets and open ground that the water covers. The base stands on higher ground."""
    return [
        (x, y)
        for y, row in enumerate(terrain)
        for x, kind in enumerate(row)
        if kind in ("road", "open") and depth[y, x] > level
    ]


def _scheduled(
    family: str, rng: np.random.Generator, terrain: list[list[str]], depth: FloatGrid, wind: tuple[float, float]
) -> list[ScheduledEventManifest]:
    """What the scenario itself brings, the same for every planner."""
    if family == "F2":
        rises = [
            ScheduledEventManifest(t=t, type=EventType.FLOOD_RISE, cells=_under_water(terrain, depth, level))
            for t, level in zip(FLOOD_RISES_S, FLOOD_LEVELS[1:])
        ]
        gust = {"wind_deg": (wind[0] + 40.0) % 360.0, "wind_mps": min(12.0, wind[1] + 1.5)}
        return sorted(
            [*rises, ScheduledEventManifest(t=450.0, type=EventType.WEATHER_CHANGE, params=gust)], key=lambda e: e.t
        )
    if family == "F3":
        shifts = []
        bearing = wind[0]
        for t in np.arange(FIRE_WIND_SHIFT_S, MISSION_DURATION_S, FIRE_WIND_SHIFT_S):
            bearing = (bearing + float(rng.uniform(30.0, 100.0)) * float(rng.choice([-1.0, 1.0]))) % 360.0
            params = {"wind_deg": round(bearing, 1), "wind_mps": round(float(rng.uniform(3.0, 7.0)), 1)}
            shifts.append(ScheduledEventManifest(t=float(t), type=EventType.WEATHER_CHANGE, params=params))
        return shifts
    shaken = _ground_near(terrain, [(24, 32), (25, 32), (24, 33)])
    return [
        ScheduledEventManifest(t=300.0, type=EventType.AFTERSHOCK, cells=shaken),
        ScheduledEventManifest(
            t=450.0,
            type=EventType.WEATHER_CHANGE,
            params={"wind_deg": (wind[0] + 45.0) % 360.0, "wind_mps": wind[1] + 2.5},
        ),
    ]


def generate_scenario(
    family: str = "F1",
    seed: int = 42,
    scenario_id: str | None = None,
    zone: str = PRACTICE,
    setup: MissionSetup | None = None,
) -> tuple[ScenarioManifest, TruthWorld]:
    """Generate the manifest and the ground truth for a seed."""
    if family not in FAMILIES:
        raise ValueError(f"There is no scenario family {family!r}. Available: {', '.join(FAMILIES)}")
    if zone not in ZONES:
        raise ValueError(f"There is no zone {zone!r}. Available: {', '.join(ZONES)}")
    setup = setup or MissionSetup()
    facts = FAMILIES[family]
    # Separate streams, so changing one part of the generator leaves the others alone.
    quake_rng, survivor_rng, event_rng, schedule_rng = (
        np.random.default_rng(s) for s in np.random.SeedSequence(seed).spawn(4)
    )
    base_terrain = mapped_terrain(zone) if ZONES[zone].mapped else synthetic_terrain()
    kinds = np.array(base_terrain)

    centre = setup.centre or facts.centre
    expected = expected_intensity(centre, facts.decay_cells)
    noise = quake_rng.normal(0.0, QUAKE_NOISE_SIGMA, size=expected.shape)
    intensity = np.clip(expected + noise, 0.0, None)
    p_collapse = 1.0 / (1.0 + np.exp(-COLLAPSE_K * (intensity - COLLAPSE_I50)))
    falls = (kinds == "building") & (quake_rng.random(intensity.shape) < p_collapse)

    # Water follows the ground, which is smooth. Buildings that are hit by it stay standing.
    depth = np.clip(expected + _smooth(noise, 2.0) * 7.0 * 0.05 / QUAKE_NOISE_SIGMA, 0.0, None)
    if family == "F2":
        realized, collapsed = [row[:] for row in base_terrain], {(int(x), int(y)) for y, x in np.argwhere(falls)}
        for x, y in _under_water(base_terrain, depth, FLOOD_LEVELS[0]):
            realized[y][x] = "water"
        # The first satellite picture shows the outline of the flood, not every street.
        for x, y in _under_water(base_terrain, expected, FLOOD_LEVELS[0]):
            base_terrain[y][x] = "water"
        kinds = np.array(base_terrain)
    else:
        realized, collapsed = _shake(quake_rng, base_terrain, falls)

    for (x, y), kind in [*((c, "rubble") for c in setup.rubble), *((c, "water") for c in setup.water)]:
        if kind == "rubble" or realized[y][x] in ("road", "open"):  # Water covers ground, not buildings
            realized[y][x] = kind

    weights = np.select(
        [falls, (kinds == "building") & (intensity >= DAMAGED_INTENSITY), kinds == "building"],
        [SURVIVOR_WEIGHTS["collapsed"], SURVIVOR_WEIGHTS["damaged"], SURVIVOR_WEIGHTS["intact"]],
        default=np.where(np.isin(kinds, ["open", "road"]), SURVIVOR_WEIGHTS["open"], 0.0),
    ).ravel()
    count = int(np.clip(survivor_rng.poisson(SURVIVORS_PER_COLLAPSE * len(collapsed)), 1, MAX_SURVIVORS))
    chosen = survivor_rng.choice(weights.size, size=count, replace=False, p=weights / weights.sum())
    survivors: dict[str, SurvivorTruth] = {}
    for i, index in enumerate(chosen, start=1):
        cell = (int(index % GRID_WIDTH), int(index // GRID_WIDTH))
        urgency = str(survivor_rng.choice(list(URGENCY_PRIOR), p=list(URGENCY_PRIOR.values())))
        survivors[f"V{i}"] = SurvivorTruth(id=f"V{i}", cell=cell, urgency=urgency)
    if setup.survivors is not None:
        survivors = {
            f"V{i}": SurvivorTruth(id=f"V{i}", cell=s.cell, urgency=s.urgency)
            for i, s in enumerate(setup.survivors, start=1)
        }

    fire = setup.fire or facts.plume_source
    wind = (
        facts.wind[0] if setup.wind_deg is None else setup.wind_deg,
        facts.wind[1] if setup.wind_mps is None else setup.wind_mps,
    )
    scheduled = _scheduled(family, schedule_rng, realized, depth, wind)
    roster = setup.roster(family)
    pads = staging_pads(list(roster))
    agents = {
        aid: AgentTruth(
            id=aid,
            type_id=type_id,
            pos=pads[aid],
            alt_band=band,
            kits=STANDARD_AGENT_TYPES[type_id].payload_capacity,
        )
        for aid, (type_id, band) in roster.items()
    }
    scen_id = scenario_id or (f"{family}_s{seed:04d}" if zone == PRACTICE else f"{family}_{zone}_s{seed:04d}")
    if scenario_id is None and not setup.standard:
        scen_id += "_custom"
    manifest = ScenarioManifest(
        scenario_id=scen_id,
        family=family,  # type: ignore[arg-type]
        seed=seed,
        map=MapManifest(
            source="osm" if ZONES[zone].mapped else "synthetic",
            zone=zone,
            origin_latlon=(ZONES[zone].centre[1], ZONES[zone].centre[0]),
            attribution="© OpenStreetMap contributors (ODbL)" if ZONES[zone].mapped else "",
        ),
        quake=QuakeManifest(epicentre_cell=centre, intensity_decay_cells=facts.decay_cells),
        survivors=[
            SurvivorManifest(id=s.id, cell=s.cell, urgency=s.urgency)  # type: ignore[arg-type]
            for s in survivors.values()
        ],
        plume=PlumeManifest(source_cell=fire, strength=facts.plume_strength, wind_deg=wind[0], wind_mps=wind[1]),
        scheduled_events=scheduled,
        agents=list(agents),
    )
    buildings = [(int(x), int(y)) for y, x in np.argwhere(kinds == "building")]
    truth = TruthWorld(
        scenario_id=scen_id,
        seed=seed,
        base_terrain=base_terrain,
        realized_terrain=realized,
        epicentre=centre,
        intensity_field=intensity,
        collapsed_buildings=collapsed,
        plume_source=fire,
        plume_strength=facts.plume_strength,
        wind_deg=wind[0],
        wind_mps=wind[1],
        survivors=survivors,
        agents=agents,
        stochastic_events=_stochastic_events(
            event_rng,
            buildings,
            list(roster),
            facts.aftershocks,
            facts.link_drop_factor * setup.stress.dropouts,
        ),
    )
    return manifest, truth


def aftershock_cells(
    terrain: list[list[str]], centre: tuple[int, int], rng: np.random.Generator, radius: int = 2
) -> list[tuple[int, int]]:
    """Cells an aftershock turns to rubble around its centre: some buildings, and nearby road."""
    cells: list[tuple[int, int]] = []
    for y in range(max(0, centre[1] - radius), min(GRID_HEIGHT, centre[1] + radius + 1)):
        for x in range(max(0, centre[0] - radius), min(GRID_WIDTH, centre[0] + radius + 1)):
            near_base = math.hypot(x - BASE_COORDINATES[0], y - BASE_COORDINATES[1]) < 4
            if near_base or terrain[y][x] not in ("building", "road", "open"):
                continue
            chance = 1.0 if (x, y) == centre else {"building": 0.5, "road": 0.35, "open": 0.1}[terrain[y][x]]
            if rng.random() < chance:
                cells.append((x, y))
    return cells
