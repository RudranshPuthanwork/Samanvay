"""Plans as data: what the planner builds, Foresight forecasts and the mission commits."""

from dataclasses import dataclass, field
from typing import Final, Literal

import numpy as np

from samanvay.core.belief import FloatGrid
from samanvay.core.grid import Cell
from samanvay.core.models import Leg

RouteMode = Literal["standard", "clear", "direct"]
CURRENT: Final = "P-current"


@dataclass(frozen=True)
class AgentStart:
    """Where an agent begins its schedule."""

    id: str
    type: str
    pos: Cell
    battery: float
    kits: int
    t: float
    dwelling_on: str | None = None  # Task being worked on right now


@dataclass
class Schedule:
    """A timed plan. ``times``, ``cells`` and ``charge`` describe the expected trajectory."""

    agent_id: str
    type_id: str
    legs: list[Leg] = field(default_factory=list)
    done_t: dict[str, float] = field(default_factory=dict)
    value: float = 0.0
    times: list[float] = field(default_factory=list)
    cells: list[Cell] = field(default_factory=list)
    charge: list[float] = field(default_factory=list)  # Cumulative battery use; falls while charging
    homing: list[tuple[float, float]] = field(default_factory=list)  # Spans spent going home or on a pad

    @property
    def end_t(self) -> float:
        return self.times[-1]

    @property
    def route(self) -> list[Cell]:
        return [cell for leg in self.legs for cell in leg.waypoints]

    def trace(self, t0: float, dt: float, steps: int) -> tuple[FloatGrid, FloatGrid, FloatGrid]:
        """Expected x, y and cumulative battery use at ``t0 + i * dt``."""
        at = t0 + dt * np.arange(steps + 1)
        xs = np.interp(at, self.times, [c[0] for c in self.cells])
        ys = np.interp(at, self.times, [c[1] for c in self.cells])
        return xs, ys, np.interp(at, self.times, self.charge)

    def position_at(self, t: float) -> tuple[float, float]:
        x, y, _ = self.trace(t, 1.0, 0)
        return float(x[0]), float(y[0])


@dataclass(frozen=True)
class Bid:
    """The winning bid for one task, kept for the explanation."""

    task_id: str
    agent_id: str
    gain: float  # Expected aid added to the agent's schedule
    done_t: float
    runner_up: str | None
    runner_up_gain: float | None


@dataclass
class Plan:
    """One complete way to run the swarm from now on."""

    id: str
    summary: str
    queues: dict[str, list[str]]
    schedules: dict[str, Schedule]
    modes: dict[str, RouteMode]
    bids: list[Bid] = field(default_factory=list)
    unassigned: list[str] = field(default_factory=list)
    shed: list[str] = field(default_factory=list)

    def signature(self) -> tuple[object, ...]:
        """Two plans with the same work in the same order over the same cells are one plan."""
        return (
            tuple(sorted((a, tuple(q)) for a, q in self.queues.items())),
            tuple(sorted((a, tuple(s.route)) for a, s in self.schedules.items())),
        )
