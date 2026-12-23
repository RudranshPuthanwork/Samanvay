"""Safety shield (Spec 6.6.1): hard limits that hold whatever the planner decides.

The shield reads the belief and the committed route of each agent and looks 60 s ahead.
It imports nothing from W2 or W4, so a planning bug cannot disable it.
"""

import math
from dataclasses import dataclass
from typing import Final, Literal

import numpy as np

from samanvay.core.belief import BeliefState, FloatGrid
from samanvay.core.constants import (
    BASE_COORDINATES,
    BASE_PAD_RADIUS_CELLS,
    CELL_METERS,
    MAX_ALTITUDE_BAND,
    PLUME_NO_FLY_THRESHOLD,
    PLUME_UPDATE_S,
    SHIELD_LOOKAHEAD_S,
)
from samanvay.core.energy import drain_rate, ground_speed, reserve_at
from samanvay.core.grid import Cell, in_grid
from samanvay.core.models import AgentState, Task
from samanvay.core.plume import forecast_plume
from samanvay.core.registry import STANDARD_AGENT_TYPES, is_air

Invariant = Literal["I1", "I2", "I3", "I4", "I5", "I6"]
Action = Literal["hold", "return", "retreat", "reject"]

_OFF_DUTY: Final = ("lost", "failed")


@dataclass(frozen=True)
class Violation:
    """A limit about to be broken, and what the shield does instead."""

    agent_id: str
    invariant: Invariant
    action: Action
    cell: Cell
    lead_s: float = 0.0  # Seconds until the limit would be broken
    hazard: float | None = None
    battery: float | None = None
    reserve: float | None = None
    other: str | None = None
    retreat_to: Cell | None = None


def on_pad(cell: tuple[float, float]) -> bool:
    return max(abs(cell[0] - BASE_COORDINATES[0]), abs(cell[1] - BASE_COORDINATES[1])) <= BASE_PAD_RADIUS_CELLS


class SafetyShield:
    """Checks all six invariants against one belief snapshot."""

    def __init__(self, belief: BeliefState, lookahead_s: float = SHIELD_LOOKAHEAD_S) -> None:
        self._belief = belief
        self._lookahead = lookahead_s
        self._fields = forecast_plume(
            belief.known_plume,
            belief.plume_source,
            belief.wind_deg,
            belief.wind_mps,
            lookahead_s,
            belief.plume_strength,
        )
        self._danger: FloatGrid = np.maximum(self._fields[0], self._fields[-1])

    def hazard_at(self, cell: Cell, lead_s: float) -> float:
        """Worst of the smoke now, at the time of arrival, and at the end of the look-ahead."""
        x, y = cell
        arrival = self._fields[min(round(lead_s / PLUME_UPDATE_S), len(self._fields) - 1)]
        return float(max(self._danger[y, x], arrival[y, x]))

    def is_safe(self, agent_type: str, cell: Cell) -> bool:
        """Whether an agent of this type may be sent to a cell at all."""
        if not in_grid(cell) or self._belief.no_fly[cell[1], cell[0]]:
            return False
        if is_air(agent_type):
            return self.hazard_at(cell, 0.0) < PLUME_NO_FLY_THRESHOLD
        return self._belief.terrain_at(cell) in STANDARD_AGENT_TYPES[agent_type].traversable

    # ------------------------------------------------------------------ one agent

    def check_route(
        self, agent: AgentState, route: list[Cell], homing: bool = False, horizon_s: float | None = None
    ) -> Violation | None:
        """First violation of I1, I2, I3 or I6 along a route, starting where the agent is."""
        horizon = self._lookahead if horizon_s is None else horizon_s
        air = is_air(agent.type)
        belief = self._belief
        elapsed, battery, here = 0.0, agent.battery, agent.pos
        traversable = STANDARD_AGENT_TYPES[agent.type].traversable
        if air and not on_pad(here) and in_grid(here):
            hazard = self.hazard_at(here, 0.0)
            if hazard >= PLUME_NO_FLY_THRESHOLD:
                return Violation(
                    agent.id, "I1", "retreat", here, hazard=round(hazard, 2), retreat_to=self._refuge(here)
                )
        for cell in route:
            if cell != here:
                dx, dy = cell[0] - here[0], cell[1] - here[1]
                speed, headwind = ground_speed(agent.type, dx, dy, belief.wind_deg, belief.wind_mps)
                step = math.hypot(dx, dy) * CELL_METERS / speed
                elapsed += step
                battery -= step * drain_rate(agent.type, agent.payload.kits, headwind)
            if elapsed > horizon:
                return None
            lead = round(elapsed, 1)
            if not in_grid(cell) or belief.no_fly[cell[1], cell[0]]:
                # Leaving a zone that was drawn over the agent is allowed; entering is not.
                if in_grid(cell) and in_grid(here) and belief.no_fly[here[1], here[0]]:
                    here = cell
                    continue
                return Violation(agent.id, "I3", "hold", cell, lead)
            if air:
                hazard = self.hazard_at(cell, elapsed)
                if hazard >= PLUME_NO_FLY_THRESHOLD:
                    return Violation(agent.id, "I1", "hold", cell, lead, hazard=round(hazard, 2))
            elif belief.terrain_at(cell) not in traversable:
                return Violation(agent.id, "I6", "hold", cell, lead)
            if not homing and not on_pad(cell):
                reserve = reserve_at(agent.type, cell, agent.payload.kits, belief.wind_deg, belief.wind_mps)
                if battery < reserve:
                    return Violation(
                        agent.id, "I2", "return", cell, lead,
                        battery=round(max(0.0, battery), 3), reserve=round(reserve, 3),
                    )  # fmt: skip
            here = cell
        return None

    def _refuge(self, cell: Cell) -> Cell | None:
        """Nearest cell that stays below the no-fly threshold."""
        ys, xs = np.nonzero((self._danger < PLUME_NO_FLY_THRESHOLD) & ~self._belief.no_fly)
        if len(xs) == 0:
            return None
        nearest = int(np.argmin((xs - cell[0]) ** 2 + (ys - cell[1]) ** 2))
        return int(xs[nearest]), int(ys[nearest])

    @staticmethod
    def check_task(agent: AgentState, task: Task) -> Violation | None:
        """I5: never give an agent work it is not equipped for."""
        spec = STANDARD_AGENT_TYPES[agent.type]
        if set(task.requires) <= spec.capabilities:
            return None
        return Violation(agent.id, "I5", "reject", task.location)

    # ------------------------------------------------------------------ the swarm

    def check_separation(self, rank: dict[str, int] | None = None) -> list[Violation]:
        """I4: two drones within a cell of each other fly in different altitude bands.

        ``rank`` gives the importance of each drone's current work; the lower rank number
        keeps moving. Drones on the pads are exempt.
        """
        rank = rank or {}
        flying = [
            a
            for a in self._belief.agents.values()
            if is_air(a.type) and a.status not in _OFF_DUTY and not on_pad(a.pos)
        ]
        found = []
        for i, a in enumerate(flying):
            for b in flying[i + 1 :]:
                close = max(abs(a.pos[0] - b.pos[0]), abs(a.pos[1] - b.pos[1])) <= 1
                if close and a.alt_band == b.alt_band:
                    yields, keeps = sorted((a, b), key=lambda s: (rank.get(s.id, 9), s.id))[::-1]
                    found.append(Violation(yields.id, "I4", "hold", yields.pos, other=keeps.id))
        return found

    def check_all(self, routes: dict[str, list[Cell]], homing: set[str], rank: dict[str, int]) -> list[Violation]:
        """Every agent that is on duty and in contact."""
        found = []
        for aid, agent in self._belief.agents.items():
            if agent.status in _OFF_DUTY or not agent.connected:
                continue
            violation = self.check_route(agent, routes.get(aid, []), aid in homing)
            if violation is not None:
                found.append(violation)
        held = {v.agent_id for v in found}
        found += [
            v
            for v in self.check_separation(rank)
            if v.agent_id not in held and self._belief.agents[v.agent_id].connected
        ]
        assert all(0 <= a.alt_band <= MAX_ALTITUDE_BAND for a in self._belief.agents.values())
        return found
