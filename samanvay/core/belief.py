"""Belief state: what the swarm knows (Spec 5.1, 6.3.4).

Planning, Foresight, the shield and the UI read this and nothing else. It changes only
when a message from an agent arrives, or when an operator reports something. It never
reads ground truth.
"""

from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray

from samanvay.core.constants import (
    COLLAPSE_I50,
    COLLAPSE_K,
    DAMAGED_INTENSITY,
    GRID_HEIGHT,
    GRID_WIDTH,
    MAX_SURVIVORS,
    QUAKE_NOISE_SIGMA,
    SURVIVOR_WEIGHTS,
    SURVIVORS_PER_COLLAPSE,
)
from samanvay.core.models import AgentState, Task

FloatGrid = NDArray[np.float64]
BoolGrid = NDArray[np.bool_]


def _zeros() -> FloatGrid:
    return np.zeros((GRID_HEIGHT, GRID_WIDTH), dtype=np.float64)


def _no_cells() -> BoolGrid:
    return np.zeros((GRID_HEIGHT, GRID_WIDTH), dtype=np.bool_)


def _open_ground() -> list[list[str]]:
    return [["open"] * GRID_WIDTH for _ in range(GRID_HEIGHT)]


@dataclass
class DetectionBelief:
    id: str
    cell: tuple[int, int]
    posterior: float
    confirmed_urgency: str | None = None
    status: str = "unverified"  # unverified, confirmed, false_alarm, aided
    first_detected_t: float = 0.0


@dataclass
class BeliefState:
    """Belief state maintained by the mission brain. Grids are indexed ``[y, x]``."""

    t: float = 0.0
    grid_size: tuple[int, int] = (GRID_WIDTH, GRID_HEIGHT)
    observed_terrain: list[list[str]] = field(default_factory=_open_ground)
    terrain_version: int = 0  # Raised on every terrain or no-fly change, so caches can expire
    no_fly: BoolGrid = field(default_factory=_no_cells)  # Operator geofence

    search_prior: FloatGrid = field(default_factory=_zeros)

    known_plume: FloatGrid = field(default_factory=_zeros)
    plume_source: tuple[int, int] | None = None
    plume_strength: float = 1.0  # Emission relative to a burning block
    wind_deg: float = 225.0
    wind_mps: float = 0.0

    agents: dict[str, AgentState] = field(default_factory=dict)
    detections: dict[str, DetectionBelief] = field(default_factory=dict)
    radio_edges: list[tuple[str, str]] = field(default_factory=list)
    tasks: dict[str, Task] = field(default_factory=dict)

    def terrain_at(self, cell: tuple[int, int]) -> str:
        return self.observed_terrain[cell[1]][cell[0]]

    def set_terrain(self, cell: tuple[int, int], kind: str) -> bool:
        """Record observed terrain. Returns True when this is news."""
        if self.observed_terrain[cell[1]][cell[0]] == kind:
            return False
        self.observed_terrain[cell[1]][cell[0]] = kind
        self.terrain_version += 1
        return True

    def get_search_prob(self, x: int, y: int) -> float:
        if 0 <= x < self.grid_size[0] and 0 <= y < self.grid_size[1]:
            return float(self.search_prior[y, x])
        return 0.0

    def update_bayesian_cell(self, x: int, y: int, detected: bool, p_detect: float, p_false_alarm: float) -> float:
        """Apply one look at cell (x, y) and return the posterior (Stone 1975).

        ``P(S | D) = P(D | S) P(S) / [P(D | S) P(S) + P(D | not S) P(not S)]``, with
        ``P(D | S) = p_detect`` for a detection and ``1 - p_detect`` for a miss.
        """
        if not (0 <= x < self.grid_size[0] and 0 <= y < self.grid_size[1]):
            return 0.0
        prior = float(self.search_prior[y, x])
        given_survivor = p_detect if detected else 1.0 - p_detect
        given_empty = p_false_alarm if detected else 1.0 - p_false_alarm
        joint = given_survivor * prior
        total = joint + given_empty * (1.0 - prior)
        posterior = joint / total if total > 1e-12 else 0.0
        self.search_prior[y, x] = min(1.0, max(0.0, posterior))
        return float(self.search_prior[y, x])


def expected_intensity(epicentre: tuple[int, int], decay_cells: float) -> FloatGrid:
    """Shaking intensity without the local noise: what is public minutes after a quake."""
    ys, xs = np.mgrid[0:GRID_HEIGHT, 0:GRID_WIDTH]
    distance = np.hypot(xs - epicentre[0], ys - epicentre[1])
    return np.asarray(np.exp(-distance / decay_cells), dtype=np.float64)


def build_search_prior(terrain: list[list[str]], epicentre: tuple[int, int], decay_cells: float) -> FloatGrid:
    """Probability that each cell holds a survivor, before any search (Spec 6.1.3 item 5).

    Uses the pre-quake footprints and the expected intensity only, never the realised
    damage. The prior sums to the expected number of survivors.
    """
    kinds = np.array(terrain)
    building = kinds == "building"
    intensity = expected_intensity(epicentre, decay_cells)
    # Average the collapse curve over the unknown local noise.
    nodes, weights = np.polynomial.hermite_e.hermegauss(9)
    p_collapse = _zeros()
    for node, weight in zip(nodes, weights / weights.sum()):
        shaken = intensity + QUAKE_NOISE_SIGMA * node
        p_collapse += weight / (1.0 + np.exp(-COLLAPSE_K * (shaken - COLLAPSE_I50)))
    standing = np.where(intensity >= DAMAGED_INTENSITY, SURVIVOR_WEIGHTS["damaged"], SURVIVOR_WEIGHTS["intact"])
    mass = np.where(
        building,
        p_collapse * SURVIVOR_WEIGHTS["collapsed"] + (1.0 - p_collapse) * standing,
        np.where((kinds == "open") | (kinds == "road"), SURVIVOR_WEIGHTS["open"], 0.0),
    )
    expected_count = min(float(MAX_SURVIVORS), SURVIVORS_PER_COLLAPSE * float(p_collapse[building].sum()))
    total = float(mass.sum())
    if total <= 0.0:
        return _zeros()
    return np.asarray(np.clip(mass * expected_count / total, 0.0, 0.5), dtype=np.float64)
