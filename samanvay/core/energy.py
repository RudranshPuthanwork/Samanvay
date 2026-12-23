"""Travel time, battery drain and the computed return reserve (Spec 6.1.4, 6.4.2)."""

import itertools
import math

from samanvay.core.constants import (
    BASE_COORDINATES,
    CELL_METERS,
    HEADWIND_DRAIN,
    MIN_GROUND_SPEED_MPS,
    MIN_RESERVE,
    WIND_COUPLING,
)
from samanvay.core.grid import Cell, octile
from samanvay.core.models import AgentState
from samanvay.core.plume import wind_vector
from samanvay.core.registry import STANDARD_AGENT_TYPES, is_air

# Streets are rarely straight: a rover's way home is longer than the open-ground distance [ASSUMPTION].
GROUND_DETOUR_FACTOR = 1.5


def ground_speed(type_id: str, dx: float, dy: float, wind_deg: float, wind_mps: float) -> tuple[float, float]:
    """Speed over ground in m/s and the headwind in m/s for a heading (dx, dy)."""
    spec = STANDARD_AGENT_TYPES[type_id]
    norm = math.hypot(dx, dy)
    if not is_air(type_id) or norm == 0.0:
        return spec.speed_mps, 0.0
    vx, vy = wind_vector(wind_deg, wind_mps)
    along = WIND_COUPLING * (vx * dx + vy * dy) / norm
    return max(MIN_GROUND_SPEED_MPS, spec.speed_mps + along), max(0.0, -along)


def drain_rate(type_id: str, kits: int, headwind: float = 0.0, moving: bool = True) -> float:
    """Battery fraction used per second away from the base."""
    spec = STANDARD_AGENT_TYPES[type_id]
    rate = spec.drain_per_s(spec.speed_mps if moving else 0.0, float(kits))
    if not moving and not is_air(type_id):
        rate *= 0.2  # A parked rover only runs its computer and radio [ASSUMPTION]
    return rate * (1.0 + HEADWIND_DRAIN * headwind)


def travel_profile(
    type_id: str, path: list[Cell], kits: int, wind_deg: float, wind_mps: float
) -> tuple[list[float], list[float]]:
    """Cumulative seconds and battery fraction at each cell of a path."""
    seconds, energy = [0.0], [0.0]
    for a, b in itertools.pairwise(path):
        dx, dy = b[0] - a[0], b[1] - a[1]
        speed, headwind = ground_speed(type_id, dx, dy, wind_deg, wind_mps)
        step = math.hypot(dx, dy) * CELL_METERS / speed
        seconds.append(seconds[-1] + step)
        energy.append(energy[-1] + step * drain_rate(type_id, kits, headwind))
    return seconds, energy


def travel(type_id: str, path: list[Cell], kits: int, wind_deg: float, wind_mps: float) -> tuple[float, float]:
    """Seconds and battery fraction needed to follow a cell path."""
    seconds, energy = travel_profile(type_id, path, kits, wind_deg, wind_mps)
    return seconds[-1], energy[-1]


def reserve_at(
    type_id: str,
    pos: tuple[float, float],
    kits: int = 0,
    wind_deg: float = 0.0,
    wind_mps: float = 0.0,
    base: tuple[int, int] = BASE_COORDINATES,
) -> float:
    """Battery fraction needed to get home from ``pos`` with a two-sigma margin.

    ``E_to_charger * (1 + 2 cv)``, as a procedure rather than a constant.
    """
    spec = STANDARD_AGENT_TYPES[type_id]
    cells = octile(pos, base)
    if not is_air(type_id):
        cells *= GROUND_DETOUR_FACTOR
    speed, headwind = ground_speed(type_id, base[0] - pos[0], base[1] - pos[1], wind_deg, wind_mps)
    energy = cells * CELL_METERS / speed * drain_rate(type_id, kits, headwind)
    return min(0.95, MIN_RESERVE + energy * (1.0 + 2.0 * spec.drain_cv))


def compute_required_reserve(agent: AgentState, base_pos: tuple[int, int] = BASE_COORDINATES) -> float:
    """Reserve for an agent where it is now, in still air."""
    return reserve_at(agent.type, agent.pos, agent.payload.kits, base=base_pos)
