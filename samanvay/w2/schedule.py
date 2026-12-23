"""Turning an ordered task list into a timed, feasible plan for one agent (Spec 6.3.3).

Battery, payload, capability and reachability are hard constraints. A schedule either
satisfies all of them, visiting the base to charge or reload where it must, or does not
exist.
"""

import itertools

from samanvay.core.constants import (
    BASE_COORDINATES,
    BASE_PAD_RADIUS_CELLS,
    CHARGE_PER_S,
    DELIVER_DWELL_S,
    DEPART_BATTERY,
    RELOAD_S,
    VERIFY_LOOK_S,
)
from samanvay.core.energy import drain_rate, reserve_at
from samanvay.core.grid import Cell
from samanvay.core.models import Leg, Task, TaskType
from samanvay.core.plans import AgentStart, Schedule
from samanvay.core.registry import STANDARD_AGENT_TYPES
from samanvay.w2.routing import MapView
from samanvay.w2.value import Valuer

VERIFY_EXPECTED_S = 2 * VERIFY_LOOK_S  # Two looks usually settle it [ASSUMPTION]


class _Builder:
    def __init__(self, start: AgentStart, view: MapView) -> None:
        self.start, self.view = start, view
        self.pos, self.battery, self.kits, self.t = start.pos, start.battery, start.kits, start.t
        self.used = 0.0
        self.out = Schedule(start.id, start.type, times=[start.t], cells=[start.pos], charge=[0.0])

    def follow(self, path: list[Cell]) -> None:
        seconds, energy = self.view.profile(self.start.type, path, self.kits)
        self.out.times += [self.t + s for s in seconds[1:]]
        self.out.charge += [self.used + e for e in energy[1:]]
        self.out.cells += path[1:]
        self.t += seconds[-1]
        self.used += energy[-1]
        self.battery -= energy[-1]
        self.pos = path[-1]

    def stay(self, seconds: float, energy: float) -> None:
        self.t += seconds
        self.used += energy
        self.battery -= energy
        self.out.times.append(self.t)
        self.out.charge.append(self.used)
        self.out.cells.append(self.pos)

    def visit_base(self) -> bool:
        """Go home, charge to full and reload."""
        path = self.view.router(self.start.type).path(self.pos, BASE_COORDINATES)
        if not path:
            return False
        left_at = self.t
        self.follow(path)
        seconds = max(RELOAD_S, (1.0 - self.battery) / CHARGE_PER_S)
        self.out.legs.append(Leg(task_id="rtb", kind="RTB", waypoints=path, dwell_s=seconds))
        self.stay(seconds, self.battery - 1.0)
        self.kits = STANDARD_AGENT_TYPES[self.start.type].payload_capacity
        self.out.homing.append((left_at, self.t))
        return True


def _on_pad(cell: Cell) -> bool:
    return max(abs(cell[0] - BASE_COORDINATES[0]), abs(cell[1] - BASE_COORDINATES[1])) <= BASE_PAD_RADIUS_CELLS


def _work_path(start: AgentStart, pos: Cell, task: Task, view: MapView) -> list[Cell]:
    """Cells to visit for a task from ``pos``, or an empty list when it cannot be done."""
    router = view.router(start.type)
    if task.type != TaskType.SEARCH:
        goal = view.standing_cell(start.type, pos, task.location)
        return router.path(pos, goal) if goal is not None else []
    usable = [c for c in task.waypoints if router.passable[c[1], c[0]]]
    if not usable or len(usable) < 0.5 * len(task.waypoints):
        return []
    path = router.path(pos, usable[0])
    if not path:
        return []
    path = list(path)
    for a, b in itertools.pairwise(usable):
        if max(abs(a[0] - b[0]), abs(a[1] - b[1])) <= 1:
            path.append(b)
            continue
        around = router.path(a, b)
        if not around:
            return []
        path += around[1:]
    return path


def build_schedule(
    start: AgentStart, tasks: list[Task], view: MapView, valuer: Valuer, cache: dict[object, list[Cell]] | None = None
) -> Schedule | None:
    """Time a task sequence, or return None when no feasible schedule exists."""
    paths = cache if cache is not None else {}
    b = _Builder(start, view)
    spec = STANDARD_AGENT_TYPES[start.type]
    if start.battery < DEPART_BATTERY and start.dwelling_on is None and _on_pad(start.pos):
        b.visit_base()
    for index, task in enumerate(tasks):
        if not set(task.requires) <= spec.capabilities:
            return None
        if task.type == TaskType.DELIVER and b.kits == 0 and not b.visit_base():
            return None
        dwell = {TaskType.DELIVER: DELIVER_DWELL_S, TaskType.VERIFY: VERIFY_EXPECTED_S}.get(task.type, 0.0)
        working = index == 0 and start.dwelling_on == task.id
        for attempt in (0, 1):
            key = (id(view), start.type, b.pos, task.id, len(task.waypoints))
            if working:
                path = [b.pos]
            else:
                if key not in paths:
                    paths[key] = _work_path(start, b.pos, task, view)
                path = paths[key]
            if not path:
                return None
            _, energy = view.profile(start.type, path, b.kits)
            left = b.battery - energy[-1] - dwell * drain_rate(start.type, b.kits)
            if left >= reserve_at(start.type, path[-1], b.kits, *view.wind) or working:
                break
            if attempt or b.battery > 0.99 or not b.visit_base():
                return None
        b.follow(path)
        if dwell:
            b.stay(dwell, dwell * drain_rate(start.type, b.kits, moving=False))
        if task.type == TaskType.DELIVER:
            b.kits -= 1
        b.out.done_t[task.id] = b.t
        b.out.value += valuer.value(task, b.t)
        b.out.legs.append(
            Leg(
                task_id=task.id,
                kind=task.type.value,  # type: ignore[arg-type]
                waypoints=path,
                dwell_s=dwell,
                target=None if task.type == TaskType.SEARCH else task.location,
                prior=task.value_model.p_real,
                low_pass=task.low_pass,
            )
        )
    if not b.visit_base():
        return None
    return b.out


def relay_schedule(start: AgentStart, post: Cell, view: MapView, hold_s: float = 900.0) -> Schedule | None:
    """Fly to a relay post and hold there until the reserve calls the relay home."""
    path = view.router(start.type).path(start.pos, post)
    if not path:
        return None
    b = _Builder(start, view)
    b.follow(path)
    reserve = reserve_at(start.type, post, 0, *view.wind)
    rate = drain_rate(start.type, 0, moving=False)
    if b.battery - 60.0 * rate < reserve:
        return None
    seconds = min(hold_s, (b.battery - reserve) / rate)
    b.stay(seconds, seconds * rate)
    b.out.legs.append(Leg(task_id="relay", kind="RELAY", waypoints=path, dwell_s=seconds, target=post))
    return b.out if b.visit_base() else None


def return_schedule(start: AgentStart, view: MapView) -> Schedule | None:
    """Go home and charge, with nothing else to do."""
    b = _Builder(start, view)
    return b.out if b.visit_base() else None
