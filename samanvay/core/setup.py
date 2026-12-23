"""What a mission starts from: the kind of disaster, the fleet and any changes to them.

A ``MissionSetup`` is plain data. It is written to the run log, so a mission built in the
Scenario Lab replays exactly like any other.
"""

import math
from collections import Counter
from dataclasses import dataclass
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from samanvay.core.constants import BASE_COORDINATES, GRID_HEIGHT, GRID_WIDTH, MAX_SURVIVORS
from samanvay.core.registry import STANDARD_AGENT_TYPES, AgentTypeDeclaration, is_air, register

FamilyId = Literal["F1", "F2", "F3", "F4"]


@dataclass(frozen=True)
class Family:
    """The public facts about one kind of disaster (Spec 6.1.6). All values [ASSUMPTION]."""

    name: str
    centre: tuple[int, int]  # Epicentre, breach or fire, in cells
    decay_cells: float  # How fast the damage falls off with distance
    wind: tuple[float, float]  # Bearing it blows from, and speed in m/s
    plume_source: tuple[int, int] | None
    plume_strength: float = 1.0
    aftershocks: bool = False
    night: bool = False
    link_drop_factor: float = 1.0  # How many times more often a radio link drops


FAMILIES: Final[dict[str, Family]] = {
    "F1": Family("Urban earthquake", (12, 38), 28.0, (225.0, 4.0), (32, 22), aftershocks=True),
    "F2": Family("Flood", (18, 40), 28.0, (250.0, 6.5), None),
    "F3": Family("Industrial fire", (32, 22), 16.0, (225.0, 4.5), (32, 22), plume_strength=1.6),
    "F4": Family(
        "Earthquake at night, weak radio", (12, 38), 28.0, (225.0, 4.0), (32, 22),
        aftershocks=True, night=True, link_drop_factor=2.5,
    ),
}  # fmt: skip

DEFAULT_FLEET: Final = ("scout_drone", "scout_drone", "cargo_drone", "ground_rover", "relay_drone")
MAX_FLEET: Final = 8
# Fixed altitude bands (Spec 6.3.5): relay 4, scouts 3 and 2, cargo 1. Extra drones share
# a band, and the shield keeps drones in one band apart.
_BANDS: Final = {"relay": (4,), "scout": (3, 2), "cargo": (1,), "rover": (0,)}


class Stress(BaseModel):
    """Makes the world differ from what every planner assumes. Used only to test robustness."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    drain: float = Field(default=1.0, ge=0.5, le=3.0)
    detection: float = Field(default=1.0, ge=0.3, le=1.0)
    wind: float = Field(default=1.0, ge=0.5, le=2.0)
    dropouts: float = Field(default=1.0, ge=0.0, le=5.0)


class PlacedSurvivor(BaseModel):
    """A survivor put on the map by hand. Ground truth: the planner never sees it."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    cell: tuple[int, int]
    urgency: Literal["critical", "serious", "stable"]


class MissionSetup(BaseModel):
    """Changes to a family's standard scenario. Everything left out keeps its standard value."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    centre: tuple[int, int] | None = None
    wind_deg: float | None = Field(default=None, ge=0.0, lt=360.0)
    wind_mps: float | None = Field(default=None, ge=0.0, le=12.0)
    fire: tuple[int, int] | None = None
    fleet: list[str] | None = Field(default=None, min_length=1, max_length=MAX_FLEET)
    declared: list[AgentTypeDeclaration] = Field(default_factory=list, max_length=4)
    rubble: list[tuple[int, int]] = Field(default_factory=list, max_length=400)
    water: list[tuple[int, int]] = Field(default_factory=list, max_length=400)
    survivors: list[PlacedSurvivor] | None = Field(default=None, min_length=1, max_length=MAX_SURVIVORS)
    stress: Stress = Stress()

    @model_validator(mode="after")
    def _makes_sense(self) -> "MissionSetup":
        for label, cell in (("centre", self.centre), ("fire", self.fire)):
            if cell is None:
                continue
            if not (0 <= cell[0] < GRID_WIDTH and 0 <= cell[1] < GRID_HEIGHT):
                raise ValueError(f"The {label} must be on the map.")
            if max(abs(cell[0] - BASE_COORDINATES[0]), abs(cell[1] - BASE_COORDINATES[1])) < 10:
                raise ValueError(f"The {label} is too close to the base. Keep it at least 100 m away.")
        placed = [*self.rubble, *self.water, *(s.cell for s in self.survivors or [])]
        if any(not (0 <= x < GRID_WIDTH and 0 <= y < GRID_HEIGHT) for x, y in placed):
            raise ValueError("Everything placed by hand must be on the map.")
        if any(math.dist(cell, BASE_COORDINATES) < 4 for cell in [*self.rubble, *self.water]):
            raise ValueError("Keep rubble and water at least 40 m away from the base.")
        for declaration in self.declared:
            problems = declaration.problems()
            if problems:
                raise ValueError(" ".join(problems))
        if self.fleet is not None:
            skills: dict[str, set[str]] = {d.id: {*d.skills} for d in self.declared}
            known = {**{t: set(s.capabilities) for t, s in STANDARD_AGENT_TYPES.items()}, **skills}
            unknown = [t for t in self.fleet if t not in known]
            if unknown:
                raise ValueError(f"Unknown agent type: {', '.join(unknown)}.")
            if not any("aerial_search" in known[t] for t in self.fleet):
                raise ValueError("The fleet needs at least one agent that can search from the air.")
            if sum("relay" in known[t] for t in self.fleet) > 1:
                raise ValueError("The planner places one relay. Use at most one relay agent.")
        return self

    @property
    def standard(self) -> bool:
        return self == MissionSetup()

    def roster(self, family: str) -> dict[str, tuple[str, int]]:
        """Agent id to type and altitude band."""
        for declaration in self.declared:
            register(declaration)
        counts: Counter[str] = Counter()
        roster: dict[str, tuple[str, int]] = {}
        for base_type in self.fleet or DEFAULT_FLEET:
            type_id = f"{base_type}_night" if FAMILIES[family].night else base_type
            type_id = type_id if type_id in STANDARD_AGENT_TYPES else base_type
            symbol = STANDARD_AGENT_TYPES[type_id].symbol
            standard = base_type.removesuffix("_night") in DEFAULT_FLEET
            prefix = symbol if standard else base_type.split("_")[-1]
            counts[prefix] += 1
            bands = _BANDS[symbol] if is_air(type_id) else (0,)
            roster[f"{prefix}-{counts[prefix]}"] = (type_id, bands[(counts[prefix] - 1) % len(bands)])
        return roster


def staging_pads(agent_ids: list[str]) -> dict[str, tuple[float, float]]:
    """A pad beside the base for each agent. The standard fleet keeps its usual ones."""
    usual = {"scout-1": (1.0, 2.0), "scout-2": (2.0, 1.0), "cargo-1": (2.0, 3.0), "rover-1": (3.0, 2.0),
             "relay-1": (3.0, 3.0)}  # fmt: skip
    spare = [(1.0, 1.0), (3.0, 1.0), (1.0, 3.0), *usual.values()]
    pads = {aid: usual[aid] for aid in agent_ids if aid in usual}
    free = [p for p in spare if p not in pads.values()]
    for aid in agent_ids:
        if aid not in pads:
            pads[aid] = free.pop(0)
    return pads
