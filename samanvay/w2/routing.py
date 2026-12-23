"""Routes that respect terrain, no-fly zones and forecast smoke (Spec 6.3.5)."""

from typing import Final

import numpy as np

from samanvay.core.belief import BeliefState, FloatGrid
from samanvay.core.constants import HAZARD_ROUTE_WEIGHT, PLUME_NO_FLY_THRESHOLD, SMOKE_CLEAR_LEVEL
from samanvay.core.energy import travel_profile
from samanvay.core.grid import Cell, Router, in_grid, terrain_mask
from samanvay.core.plans import RouteMode
from samanvay.core.plume import forecast_plume
from samanvay.core.registry import STANDARD_AGENT_TYPES, is_air

# Smoke a route must respect: the worst expected in each cell over this horizon. The
# shield looks 60 s ahead, so planning further than that keeps the two in agreement.
ROUTE_HORIZON_S: Final[float] = 120.0


class SmokeOutlook:
    """Smoke now and forecast, shared by every route planned from one belief."""

    def __init__(self, belief: BeliefState) -> None:
        self.fields = forecast_plume(
            belief.known_plume,
            belief.plume_source,
            belief.wind_deg,
            belief.wind_mps,
            ROUTE_HORIZON_S,
            belief.plume_strength,
        )
        self.worst: FloatGrid = np.max(np.stack(self.fields), axis=0)


class MapView:
    """The map as one routing policy sees it.

    - ``standard``: detours around smoke, weighing distance against density
    - ``clear``: stays out of all but trace smoke
    - ``direct``: takes the shortest way that is still outside the no-fly smoke
    """

    def __init__(self, belief: BeliefState, mode: RouteMode = "standard", smoke: SmokeOutlook | None = None):
        self.mode = mode
        self.wind = (belief.wind_deg, belief.wind_mps)
        worst = (smoke or SmokeOutlook(belief)).worst
        limit = SMOKE_CLEAR_LEVEL if mode == "clear" else PLUME_NO_FLY_THRESHOLD
        self._routers: dict[str, Router] = {}
        for type_id, spec in STANDARD_AGENT_TYPES.items():
            key = ",".join(sorted(spec.traversable))
            if key not in self._routers:
                passable = terrain_mask(belief.observed_terrain, spec.traversable) & ~belief.no_fly
                if is_air(type_id):
                    weight = 0.0 if mode == "direct" else HAZARD_ROUTE_WEIGHT
                    self._routers[key] = Router(passable & (worst < limit), worst, weight)
                else:
                    self._routers[key] = Router(passable)
        self._profiles: dict[tuple[str, int, int], tuple[list[float], list[float]]] = {}
        self._keep: list[list[Cell]] = []

    def router(self, type_id: str) -> Router:
        return self._routers[",".join(sorted(STANDARD_AGENT_TYPES[type_id].traversable))]

    def profile(self, type_id: str, path: list[Cell], kits: int) -> tuple[list[float], list[float]]:
        """Cumulative seconds and battery along a cached path."""
        key = (type_id, kits, id(path))
        if key not in self._profiles:
            self._profiles[key] = travel_profile(type_id, path, kits, *self.wind)
            self._keep.append(path)  # Holds the path so its id stays unique
        return self._profiles[key]

    def standing_cell(self, type_id: str, start: Cell, target: Cell) -> Cell | None:
        """Where to work on a target: on it, or beside it when it cannot be entered."""
        router = self.router(type_id)
        if router.passable[target[1], target[0]]:
            return target
        if is_air(type_id):
            return None  # A drone works overhead; if it may not be there, it waits.
        around = [(target[0] + dx, target[1] + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy]
        reachable = [
            (len(path), cell)
            for cell in around
            if in_grid(cell) and router.passable[cell[1], cell[0]] and (path := router.path(start, cell))
        ]
        return min(reachable)[1] if reachable else None
