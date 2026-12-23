"""Committed plans: what each agent has been told to do, and whether it still holds it.

``Dispatcher`` keeps the queues, sends plans, renews leases and releases work that a
silent agent can no longer be trusted with.
"""

import math
from dataclasses import dataclass, field

from samanvay.core.belief import BeliefState
from samanvay.core.constants import BASE_COORDINATES, DELIVER_DWELL_S
from samanvay.core.grid import Cell, Router
from samanvay.core.messages import PlanUpload
from samanvay.core.models import AgentState, Leg, TaskStatus, TaskType
from samanvay.core.plans import AgentStart, Plan, RouteMode, Schedule
from samanvay.core.registry import is_relay
from samanvay.run.intake import FINISHED, Progress
from samanvay.sim.simulator import Simulator
from samanvay.w3.leases import LeaseManager, silence_limit_s

OFF_DUTY = ("lost", "failed")


@dataclass
class Commitment:
    """The plan one agent last acknowledged."""

    version: int = 0
    legs: tuple[Leg, ...] = ()
    router: Router | None = None
    hold: bool = False


@dataclass
class Dispatcher:
    belief: BeliefState
    sim: Simulator
    progress: dict[str, Progress]
    leases: LeaseManager = field(default_factory=LeaseManager)
    queues: dict[str, list[str]] = field(default_factory=dict)
    schedules: dict[str, Schedule] = field(default_factory=dict)
    modes: dict[str, RouteMode] = field(default_factory=dict)
    commitments: dict[str, Commitment] = field(default_factory=dict)
    orders: dict[str, str] = field(default_factory=dict)  # Agents flying an operator order
    # Agents back in contact whose backlog is still in the message queue. What the base
    # believes about them is out of date, so they get no new plan yet.
    catching_up: set[str] = field(default_factory=set)
    _version: int = 0

    def __post_init__(self) -> None:
        for aid in self.belief.agents:
            self.queues[aid] = []
            self.commitments[aid] = Commitment()

    # ------------------------------------------------------------------ progress

    def in_sync(self, aid: str) -> bool:
        """Whether the agent's last report was about the plan we last sent."""
        return self.progress[aid].plan_version == self.commitments[aid].version

    def current_leg(self, aid: str) -> Leg | None:
        commitment, progress = self.commitments[aid], self.progress[aid]
        index = progress.leg_index if self.in_sync(aid) else 0
        if progress.going_home and self.in_sync(aid):
            return None
        return commitment.legs[index] if index < len(commitment.legs) else None

    def remaining_route(self, aid: str) -> list[Cell]:
        """Cells the agent still means to visit."""
        commitment, progress = self.commitments[aid], self.progress[aid]
        if not self.in_sync(aid):
            return [c for leg in commitment.legs for c in leg.waypoints]
        if progress.going_home:
            return list(progress.route)
        later = commitment.legs[progress.leg_index + 1 :]
        return list(progress.route) + [c for leg in later for c in leg.waypoints]

    def is_homing(self, aid: str) -> bool:
        leg = self.current_leg(aid)
        return leg is None or leg.kind == "RTB"

    def sync_queues(self) -> set[str]:
        """Bring queues up to date with reports. Returns tasks nobody else may take yet."""
        belief = self.belief
        held: set[str] = set()
        for aid, queue in self.queues.items():
            agent = belief.agents[aid]
            queue[:] = [tid for tid in queue if belief.tasks[tid].status not in FINISHED]
            if not agent.connected or aid in self.orders or aid in self.catching_up:
                held.update(queue)
                continue
            leg = self.current_leg(aid)
            if self.in_sync(aid) and leg is not None:
                # Legs already flown whose result is still in the message queue.
                index = self.progress[aid].leg_index
                flown = {x.task_id for x in self.commitments[aid].legs[:index]}
                held.update(tid for tid in queue if tid in flown)
                queue[:] = [tid for tid in queue if tid not in flown]
                if leg.kind == "SEARCH" and leg.task_id in belief.tasks:
                    self._note_sweep(leg.task_id, self.progress[aid].route)
        return held

    def _note_sweep(self, task_id: str, route: list[Cell]) -> None:
        """Remember which part of a sweep is left, in case somebody else has to finish it."""
        task = self.belief.tasks[task_id]
        left = task.waypoints[-len(route) :] if 0 < len(route) < len(task.waypoints) else None
        if left and left[-1] == route[-1]:
            self.belief.tasks[task_id] = task.model_copy(update={"waypoints": left})

    def starts(self) -> dict[str, AgentStart]:
        """Agents that can be given work now."""
        out = {}
        for aid, agent in self.belief.agents.items():
            if agent.status in OFF_DUTY or not agent.connected or aid in self.orders or aid in self.catching_up:
                continue
            if is_relay(agent.type):
                continue
            out[aid] = self.start_of(agent)
        return out

    def start_of(self, agent: AgentState) -> AgentStart:
        leg = self.current_leg(agent.id)
        working = self.in_sync(agent.id) and self.progress[agent.id].dwelling and leg is not None
        on = leg.task_id if working and leg is not None and leg.task_id in self.queues[agent.id] else None
        return AgentStart(
            agent.id, agent.type, agent.pos, agent.battery, agent.payload.kits, self.belief.t, dwelling_on=on
        )

    # ------------------------------------------------------------------ commit

    def adopt(self, plan: Plan, routers: dict[str, Router]) -> None:
        """Make a plan the committed one, send it, and renew leases."""
        belief = self.belief
        for aid, queue in plan.queues.items():
            for tid in self.queues[aid]:
                task = belief.tasks[tid]
                if tid not in queue and task.status not in FINISHED and task.assigned_to == aid:
                    belief.tasks[tid] = task.model_copy(update={"status": TaskStatus.PENDING, "assigned_to": None})
                    self.leases.release(tid)
        for aid, queue in plan.queues.items():
            self.queues[aid] = list(queue)
            for tid in queue:
                task = belief.tasks[tid]
                if task.assigned_to != aid or task.status == TaskStatus.PENDING:
                    belief.tasks[tid] = task.model_copy(update={"status": TaskStatus.ASSIGNED, "assigned_to": aid})
            self.modes[aid] = plan.modes.get(aid, "standard")
            self.send(aid, plan.schedules[aid], routers[aid])

    def send(self, aid: str, schedule: Schedule, router: Router) -> bool:
        """Upload a schedule unless the agent is already flying exactly that."""
        self.schedules[aid] = schedule
        self.leases.renew(self.belief.agents[aid], self.belief.t, schedule.done_t)
        legs = tuple(schedule.legs)
        idle_at_base = [leg.kind for leg in legs] == ["RTB"] and len(legs[0].waypoints) <= 2
        if idle_at_base and not self.commitments[aid].legs:
            return True
        if self.in_sync(aid) and not self.commitments[aid].hold and self._same_path(aid, legs):
            return True
        return self.upload(aid, legs, router)

    def _same_path(self, aid: str, legs: tuple[Leg, ...]) -> bool:
        progress, old = self.progress[aid], self.commitments[aid].legs[self.progress[aid].leg_index :]
        if progress.going_home or len(old) != len(legs) or not legs:
            return False
        if [(x.task_id, x.kind) for x in old] != [(x.task_id, x.kind) for x in legs]:
            return False
        ahead = [list(progress.route), *(list(x.waypoints) for x in old[1:])]
        # The new path starts at the last reported cell, which the old one has just left.
        return all(new.waypoints[-len(way) :] == way for new, way in zip(legs, ahead) if way) and all(
            len(new.waypoints) - len(way) <= 2 for new, way in zip(legs, ahead)
        )

    def upload(self, aid: str, legs: tuple[Leg, ...], router: Router, hold: bool = False) -> bool:
        self._version += 1
        longest = max((until - self.belief.t for until in self._expiries(aid)), default=0.0)
        plan = PlanUpload(self._version, legs, router, silence_limit_s(longest), hold)
        if not self.sim.send_plan(aid, plan):
            return False
        self.commitments[aid] = Commitment(self._version, legs, router, hold)
        self.progress[aid] = Progress(self._version, 0, list(legs[0].waypoints) if legs else [])
        return True

    def _expiries(self, aid: str) -> list[float]:
        return [e for tid in self.queues[aid] if (e := self.leases.expiry(tid)) is not None]

    def hold(self, aid: str) -> None:
        """Stop where it is, keeping the plan for later."""
        commitment = self.commitments[aid]
        if commitment.router is not None:
            legs = commitment.legs[self.progress[aid].leg_index :] if self.in_sync(aid) else commitment.legs
            self.upload(aid, legs, commitment.router, hold=True)

    def go_to(self, aid: str, name: str, path: list[Cell], router: Router, stay_s: float = 0.0) -> bool:
        """Send an agent somewhere outside the auction, then home."""
        home = router.path(path[-1], BASE_COORDINATES)
        legs = [Leg(task_id=name, kind="GOTO", waypoints=path, dwell_s=stay_s)]
        if home:
            legs.append(Leg(task_id="rtb", kind="RTB", waypoints=home, dwell_s=DELIVER_DWELL_S))
        return self.upload(aid, tuple(legs), router)

    # ------------------------------------------------------------------ leases

    def renew_leases(self) -> None:
        """Agents in contact keep their leases. A silent agent's leases run down."""
        for aid, agent in self.belief.agents.items():
            schedule = self.schedules.get(aid)
            if agent.connected and schedule is not None:
                expected = {tid: schedule.done_t[tid] for tid in self.queues[aid] if tid in schedule.done_t}
                self.leases.renew(agent, self.belief.t, expected)

    def expire_leases(self, aid: str) -> list[str]:
        """Release tasks whose lease ran out in silence."""
        released = []
        for tid in self.leases.expired(aid, self.belief.t):
            self.leases.release(tid)
            if tid in self.queues[aid]:
                self.queues[aid].remove(tid)
                self._reopen(tid)
                released.append(tid)
        return released

    def release_queue(self, aid: str) -> list[str]:
        """Free the work of a silent agent at once, whether or not it is still doing it."""
        released = [t for t in self.queues[aid] if self.belief.tasks[t].status not in FINISHED]
        for tid in released:
            self.leases.release(tid)
            self._reopen(tid)
        self.queues[aid] = []
        return released

    def release_all(self, aid: str) -> list[str]:
        """Take everything away from an agent that is out of action."""
        released = [t for t in self.queues[aid] if self.belief.tasks[t].status not in FINISHED]
        for tid in released:
            self.leases.release(tid)
            self._reopen(tid)
        self.queues[aid] = []
        self.schedules.pop(aid, None)
        return released

    def _reopen(self, tid: str) -> None:
        task = self.belief.tasks[tid]
        self.belief.tasks[tid] = task.model_copy(update={"status": TaskStatus.PENDING, "assigned_to": None})

    # ------------------------------------------------------------------ display

    def publish(self) -> None:
        """Write queue, route, lease and task status into the belief for the console."""
        belief = self.belief
        for aid, agent in belief.agents.items():
            queue = [t for t in self.queues[aid] if belief.tasks[t].status not in FINISHED]
            route = [] if agent.status in OFF_DUTY else self._shown_route(aid)
            belief.agents[aid] = agent.model_copy(
                update={"queue": queue, "route": route, "lease": self.leases.current(queue)}
            )
            leg = self.current_leg(aid)
            if leg is not None and leg.task_id in queue and agent.connected:
                task = belief.tasks[leg.task_id]
                if task.status == TaskStatus.ASSIGNED:
                    belief.tasks[task.id] = task.model_copy(update={"status": TaskStatus.EXECUTING})

    def _shown_route(self, aid: str) -> list[Cell]:
        """The rest of the current leg; silent agents are shown on their predicted route."""
        if not self.belief.agents[aid].connected:
            return self.remaining_route(aid)
        leg = self.current_leg(aid)
        if leg is None:
            return list(self.progress[aid].route)
        return list(self.progress[aid].route) if self.in_sync(aid) else list(leg.waypoints)

    def predicted(self, aid: str, t: float) -> tuple[float, float]:
        """Where an agent is expected to be at a later time."""
        schedule = self.schedules.get(aid)
        if schedule is None or not math.isfinite(t):
            pos = self.belief.agents[aid].pos
            return float(pos[0]), float(pos[1])
        return schedule.position_at(t)

    def rank(self) -> dict[str, int]:
        """Importance of what each agent is doing: 1 for a rescue, 2 for a check, 3 for search."""
        order = {TaskType.DELIVER: 1, TaskType.VERIFY: 2, TaskType.SEARCH: 3}
        return {aid: order.get(self.belief.tasks[queue[0]].type, 4) for aid, queue in self.queues.items() if queue}
