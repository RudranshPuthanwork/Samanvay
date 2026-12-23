"""Standard agent types (Spec 6.1.2). All values are [ASSUMPTION], not hardware claims.

Capabilities name what a task may require:

- ``aerial_search``: sweep a sub-sector from the air
- ``verify``: take a close look at a detection
- ``deliver``: hand over a medical kit
- ``relay``: hover as a radio relay
"""

import re
from collections.abc import Iterable
from dataclasses import replace
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field

from samanvay.core.extensibility import AgentTypeSpec, SensorModel


def _scout_drain(speed: float, payload: float) -> float:
    # 25 min endurance -> 1 / 1500s ≈ 0.00067/s
    return 0.00067 * (1.0 + 0.05 * (speed / 8.0))


def _cargo_drain(speed: float, payload: float) -> float:
    # 18 min loaded (0.00092/s), 28 min empty (0.00059/s)
    base = 0.00059 if payload == 0 else 0.00092
    return base * (1.0 + 0.05 * (speed / 5.0))


def _rover_drain(speed: float, payload: float) -> float:
    # 120 min endurance -> 1 / 7200s ≈ 0.000138/s
    return 0.00014 * (1.0 + 0.02 * payload)


def _relay_drain(speed: float, payload: float) -> float:
    # 40 min endurance -> 1 / 2400s ≈ 0.000416/s
    return 0.00042 * (1.0 + 0.03 * (speed / 6.0))


# A scout flying a low pass (ASR 2 sweeps and verification) sees less ground, more reliably.
LOW_PASS_SENSOR: Final[SensorModel] = SensorModel(footprint_radius=1, p_detect=0.90, p_false_alarm=0.001)

# Every known agent type. Declared types join it through ``register``.
STANDARD_AGENT_TYPES: Final[dict[str, AgentTypeSpec]] = {
    "scout_drone": AgentTypeSpec(
        id="scout_drone",
        capabilities=frozenset({"move_air", "aerial_search", "verify"}),
        traversable=frozenset({"road", "open", "building", "rubble", "water", "base"}),
        speed_mps=8.0,
        drain_per_s=_scout_drain,
        drain_cv=0.08,
        radio_range_m=300.0,
        payload_capacity=0,
        sensor=SensorModel(footprint_radius=2, p_detect=0.75, p_false_alarm=0.003),
        low_pass_sensor=LOW_PASS_SENSOR,
        name="Scout drone",
        symbol="scout",
    ),
    "cargo_drone": AgentTypeSpec(
        id="cargo_drone",
        capabilities=frozenset({"move_air", "deliver"}),
        traversable=frozenset({"road", "open", "building", "rubble", "water", "base"}),
        speed_mps=5.0,
        drain_per_s=_cargo_drain,
        drain_cv=0.10,
        radio_range_m=300.0,
        payload_capacity=1,
        sensor=None,
        name="Cargo drone",
        symbol="cargo",
    ),
    "ground_rover": AgentTypeSpec(
        id="ground_rover",
        capabilities=frozenset({"move_ground", "verify", "deliver"}),
        traversable=frozenset({"road", "open", "base"}),  # Cannot cross rubble or water
        speed_mps=1.5,
        drain_per_s=_rover_drain,
        drain_cv=0.05,
        radio_range_m=150.0,
        payload_capacity=4,
        sensor=SensorModel(footprint_radius=1, p_detect=0.98, p_false_alarm=0.0005),
        name="Ground rover",
        symbol="rover",
    ),
    "relay_drone": AgentTypeSpec(
        id="relay_drone",
        capabilities=frozenset({"move_air", "relay"}),
        traversable=frozenset({"road", "open", "building", "rubble", "water", "base"}),
        speed_mps=6.0,
        drain_per_s=_relay_drain,
        drain_cv=0.06,
        radio_range_m=600.0,
        payload_capacity=0,
        sensor=None,
        name="Relay drone",
        symbol="relay",
    ),
}

# -----------------------------------------------------------------------------
# Night versions for family F4: the same machines, seeing less and heard less far [ASSUMPTION]
# -----------------------------------------------------------------------------
NIGHT_DETECTION: Final = 0.75  # Factor on the chance of noticing a survivor
NIGHT_RADIO: Final = 0.6  # Factor on radio range


def _dimmer(sensor: SensorModel | None) -> SensorModel | None:
    return None if sensor is None else replace(sensor, p_detect=round(sensor.p_detect * NIGHT_DETECTION, 3))


for _spec in list(STANDARD_AGENT_TYPES.values()):
    STANDARD_AGENT_TYPES[f"{_spec.id}_night"] = replace(
        _spec,
        id=f"{_spec.id}_night",
        name=f"{_spec.name}, night",
        radio_range_m=_spec.radio_range_m * NIGHT_RADIO,
        sensor=_dimmer(_spec.sensor),
        low_pass_sensor=_dimmer(_spec.low_pass_sensor),
    )
BUILT_IN: Final = frozenset(STANDARD_AGENT_TYPES)


# -----------------------------------------------------------------------------
# Declared types (Spec 5.5). Data only: a declaration can never carry code.
# -----------------------------------------------------------------------------
class SensorDeclaration(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    footprint_radius: int = Field(ge=0, le=4)
    p_detect: float = Field(gt=0.05, lt=1.0)
    p_false_alarm: float = Field(gt=0.0, lt=0.05)


class AgentTypeDeclaration(BaseModel):
    """A new agent type as plain values, checked before the planner ever sees it."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    id: str = Field(pattern=r"^[a-z][a-z0-9_]{2,31}$")
    name: str = Field(min_length=1, max_length=40)
    moves: Literal["air", "ground"]
    skills: list[Literal["aerial_search", "verify", "deliver", "relay"]] = Field(min_length=1, max_length=4)
    crosses: list[Literal["road", "open", "building", "rubble", "water"]] = Field(
        default=["road", "open"], max_length=5
    )
    speed_mps: float = Field(gt=0.1, le=20.0)
    endurance_min: float = Field(ge=5.0, le=600.0)
    radio_range_m: float = Field(ge=50.0, le=2000.0)
    kits: int = Field(default=0, ge=0, le=10)
    sensor: SensorDeclaration | None = None

    def problems(self) -> list[str]:
        """What would make this type useless or contradictory."""
        out = []
        if self.id in BUILT_IN:
            out.append(f"{self.id} is a built-in type. Choose another id.")
        if self.moves == "ground" and {"aerial_search", "relay"} & set(self.skills):
            out.append("Searching from the air and relaying need an agent that flies.")
        if "deliver" in self.skills and self.kits == 0:
            out.append("An agent that delivers needs room for at least one kit.")
        if {"aerial_search", "verify"} & set(self.skills) and self.sensor is None:
            out.append("Searching and checking need a sensor.")
        if self.moves == "ground" and not {"road", "open"} <= set(self.crosses):
            out.append("A ground agent must cross road and open ground to leave the base.")
        return out


def register(declaration: AgentTypeDeclaration) -> AgentTypeSpec:
    """Add a declared type. The planner needs no change: it reads capabilities, terrain and speed."""
    problems = declaration.problems()
    if problems:
        raise ValueError(" ".join(problems))
    rate = 1.0 / (declaration.endurance_min * 60.0)
    air = declaration.moves == "air"
    everything = frozenset({"road", "open", "building", "rubble", "water", "base"})
    skills = set(declaration.skills)
    spec = AgentTypeSpec(
        id=declaration.id,
        capabilities=frozenset({f"move_{declaration.moves}", *skills}),
        traversable=everything if air else frozenset({*declaration.crosses, "base"}),
        speed_mps=declaration.speed_mps,
        drain_per_s=lambda speed, payload: rate,
        drain_cv=0.08,
        radio_range_m=declaration.radio_range_m,
        payload_capacity=declaration.kits,
        sensor=None if declaration.sensor is None else SensorModel(**declaration.sensor.model_dump()),
        low_pass_sensor=None,
        name=re.sub(r"\s+", " ", declaration.name).strip(),
        symbol=(
            "scout" if "aerial_search" in skills else "relay" if "relay" in skills else "cargo" if air else "rover"
        ),
    )
    STANDARD_AGENT_TYPES[spec.id] = spec
    return spec


INSPECTION_CRAWLER: Final = AgentTypeDeclaration(
    id="inspection_crawler",
    name="Inspection crawler",
    moves="ground",
    skills=["verify"],
    crosses=["road", "open", "rubble"],
    speed_mps=0.8,
    endurance_min=90.0,
    radio_range_m=200.0,
    sensor=SensorDeclaration(footprint_radius=1, p_detect=0.97, p_false_alarm=0.0005),
)


def sensor_for(type_id: str, low_pass: bool) -> SensorModel | None:
    """Sensor model an agent type uses for a normal or a low pass."""
    spec = STANDARD_AGENT_TYPES[type_id]
    return spec.low_pass_sensor if low_pass and spec.low_pass_sensor is not None else spec.sensor


def search_sensor(types: Iterable[str], low_pass: bool) -> SensorModel:
    """Sensor of the fleet's first aerial searcher, or of a scout when it has none."""
    scout = next((t for t in types if "aerial_search" in STANDARD_AGENT_TYPES[t].capabilities), "scout_drone")
    sensor = sensor_for(scout, low_pass)
    assert sensor is not None
    return sensor


def is_air(type_id: str) -> bool:
    return "move_air" in STANDARD_AGENT_TYPES[type_id].capabilities


def is_relay(type_id: str) -> bool:
    return "relay" in STANDARD_AGENT_TYPES[type_id].capabilities
