"""Scenario generator (W0 Scenario Lab, Spec 6.1).

Builds a reproducible disaster: the public manifest and the hidden ground truth. Only
family F1 (urban quake) exists. F2 to F4 are planned for milestone M5, and asking for
them is an error rather than a relabelled F1.
"""

import math

import numpy as np

from samanvay.core.constants import (
    AFTERSHOCK_MEAN_INTERVAL_S,
    AGENT_FAULT_PER_MIN,
    BASE_COORDINATES,
    BASE_STAGING_PADS,
    COLLAPSE_I50,
    COLLAPSE_K,
    DAMAGED_INTENSITY,
    GRID_HEIGHT,
    GRID_WIDTH,
    LINK_DROP_DURATION_S,
    LINK_DROP_MEAN_INTERVAL_S,
    MAX_SURVIVORS,
    MISSION_DURATION_S,
    QUAKE_DECAY_CELLS,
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
from samanvay.core.truth import AgentTruth, SurvivorTruth, TruthWorld
from samanvay.core.zones import PRACTICE, ZONES, mapped_terrain

BUILT_FAMILIES = ("F1",)

# Fixed altitude bands (Spec 6.3.5): relay 4, scouts 2 and 3, cargo 1.
ROSTER: dict[str, tuple[str, int]] = {
    "scout-1": ("scout_drone", 3),
    "scout-2": ("scout_drone", 2),
    "cargo-1": ("cargo_drone", 1),
    "rover-1": ("ground_rover", 0),
    "relay-1": ("relay_drone", 4),
}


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


def _stochastic_events(rng: np.random.Generator, buildings: list[tuple[int, int]]) -> list[ScheduledEventManifest]:
    """Draw every random disruption up front, so all policies on a seed face the same ones."""
    events: list[ScheduledEventManifest] = []
    for t in _poisson_times(rng, AFTERSHOCK_MEAN_INTERVAL_S, MISSION_DURATION_S):
        centre = buildings[int(rng.integers(len(buildings)))]
        events.append(ScheduledEventManifest(t=t, type=EventType.AFTERSHOCK, params={"cell": centre}))
    for agent_id in ROSTER:
        for t in _poisson_times(rng, LINK_DROP_MEAN_INTERVAL_S, MISSION_DURATION_S):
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


def generate_scenario(
    family: str = "F1", seed: int = 42, scenario_id: str | None = None, zone: str = PRACTICE
) -> tuple[ScenarioManifest, TruthWorld]:
    """Generate the manifest and the ground truth for a seed."""
    if family not in BUILT_FAMILIES:
        raise ValueError(f"Scenario family {family} is not built yet. Available: {', '.join(BUILT_FAMILIES)}")
    if zone not in ZONES:
        raise ValueError(f"There is no zone {zone!r}. Available: {', '.join(ZONES)}")
    # Separate streams, so changing one part of the generator leaves the others alone.
    quake_rng, survivor_rng, event_rng = (np.random.default_rng(s) for s in np.random.SeedSequence(seed).spawn(3))
    base_terrain = mapped_terrain(zone) if ZONES[zone].mapped else synthetic_terrain()
    realized = [row[:] for row in base_terrain]
    kinds = np.array(base_terrain)

    epicentre = (12, 38)
    ys, xs = np.mgrid[0:GRID_HEIGHT, 0:GRID_WIDTH]
    intensity = np.exp(-np.hypot(xs - epicentre[0], ys - epicentre[1]) / QUAKE_DECAY_CELLS)
    intensity = np.clip(intensity + quake_rng.normal(0.0, QUAKE_NOISE_SIGMA, size=intensity.shape), 0.0, None)

    p_collapse = 1.0 / (1.0 + np.exp(-COLLAPSE_K * (intensity - COLLAPSE_I50)))
    falls = (kinds == "building") & (quake_rng.random(intensity.shape) < p_collapse)
    collapsed = {(int(x), int(y)) for y, x in np.argwhere(falls)}
    for x, y in sorted(collapsed):
        realized[y][x] = "rubble"
        # Blocks stand one cell back from the street, so rubble can cross the verge to the road.
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            if quake_rng.random() >= RUBBLE_SPILL_P:
                continue
            for reach in (1, 2):
                rx, ry = x + dx * reach, y + dy * reach
                if not (0 <= rx < GRID_WIDTH and 0 <= ry < GRID_HEIGHT):
                    break
                if base_terrain[ry][rx] == "building":
                    break
                if base_terrain[ry][rx] in ("road", "open"):
                    realized[ry][rx] = "rubble"
                if base_terrain[ry][rx] == "road":
                    break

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

    plume_source = (32, 22)
    wind_deg, wind_mps = 225.0, 4.0
    shaken = _ground_near(base_terrain, [(24, 32), (25, 32), (24, 33)])
    scheduled = [
        ScheduledEventManifest(t=300.0, type=EventType.AFTERSHOCK, cells=shaken),
        ScheduledEventManifest(t=450.0, type=EventType.WEATHER_CHANGE, params={"wind_deg": 270.0, "wind_mps": 6.5}),
    ]
    agents = {
        aid: AgentTruth(
            id=aid,
            type_id=type_id,
            pos=BASE_STAGING_PADS[aid],
            alt_band=band,
            kits=STANDARD_AGENT_TYPES[type_id].payload_capacity,
        )
        for aid, (type_id, band) in ROSTER.items()
    }
    scen_id = scenario_id or (f"{family}_s{seed:04d}" if zone == PRACTICE else f"{family}_{zone}_s{seed:04d}")
    manifest = ScenarioManifest(
        scenario_id=scen_id,
        family="F1",
        seed=seed,
        map=MapManifest(
            source="osm" if ZONES[zone].mapped else "synthetic",
            zone=zone,
            origin_latlon=(ZONES[zone].centre[1], ZONES[zone].centre[0]),
            attribution="© OpenStreetMap contributors (ODbL)" if ZONES[zone].mapped else "",
        ),
        quake=QuakeManifest(epicentre_cell=epicentre, intensity_decay_cells=QUAKE_DECAY_CELLS),
        survivors=[
            SurvivorManifest(id=s.id, cell=s.cell, urgency=s.urgency)  # type: ignore[arg-type]
            for s in survivors.values()
        ],
        plume=PlumeManifest(source_cell=plume_source, wind_deg=wind_deg, wind_mps=wind_mps),
        scheduled_events=scheduled,
        agents=list(agents),
    )
    buildings = [(int(x), int(y)) for y, x in np.argwhere(kinds == "building")]
    truth = TruthWorld(
        scenario_id=scen_id,
        seed=seed,
        base_terrain=base_terrain,
        realized_terrain=realized,
        epicentre=epicentre,
        intensity_field=intensity,
        collapsed_buildings=collapsed,
        plume_source=plume_source,
        wind_deg=wind_deg,
        wind_mps=wind_mps,
        survivors=survivors,
        agents=agents,
        stochastic_events=_stochastic_events(event_rng, buildings),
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
