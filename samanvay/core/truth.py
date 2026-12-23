"""Ground truth of the simulated world (Spec 5.3.1, 6.1).

Firewall rule (Spec 5.4): only ``samanvay.sim`` and ``samanvay.eval`` may import this
module. Planning, Foresight, comms, the shield, the server and the UI never do.
"""

from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray

from samanvay.core.constants import GRID_HEIGHT, GRID_WIDTH
from samanvay.core.messages import PlanUpload
from samanvay.core.models import ScheduledEventManifest


def _grid() -> NDArray[np.float64]:
    return np.zeros((GRID_HEIGHT, GRID_WIDTH), dtype=np.float64)


@dataclass
class SurvivorTruth:
    id: str
    cell: tuple[int, int]
    urgency: str
    discovered: bool = False
    aided: bool = False
    t_discovered: float | None = None
    t_aided: float | None = None
    aided_by: str | None = None


@dataclass
class AgentTruth:
    id: str
    type_id: str
    pos: tuple[float, float]
    alt_band: int
    battery: float = 1.0
    kits: int = 0
    active: bool = True  # False after a propulsion failure
    lost: bool = False
    connected: bool = True
    comms_denied_until: float = 0.0
    silent_since: float | None = None

    # Onboard execution state
    plan: PlanUpload | None = None
    leg_index: int = 0
    waypoint_index: int = 0
    dwell_left: float = 0.0
    dwelling: bool = False
    verify_posterior: float = 0.0
    verify_urgency: str | None = None
    going_home: bool = False
    holding: bool = False
    base_time: float = 0.0
    next_detour_t: float = 0.0

    @property
    def cell(self) -> tuple[int, int]:
        return round(self.pos[0]), round(self.pos[1])


@dataclass
class TruthWorld:
    scenario_id: str
    seed: int
    base_terrain: list[list[str]]
    realized_terrain: list[list[str]]
    epicentre: tuple[int, int]
    intensity_field: NDArray[np.float64]
    collapsed_buildings: set[tuple[int, int]]
    plume_source: tuple[int, int] | None
    wind_deg: float
    wind_mps: float
    survivors: dict[str, SurvivorTruth]
    agents: dict[str, AgentTruth]
    stochastic_events: list[ScheduledEventManifest]
    plume_grid: NDArray[np.float64] = field(default_factory=_grid)
    plume_strength: float = 1.0
    t: float = 0.0
