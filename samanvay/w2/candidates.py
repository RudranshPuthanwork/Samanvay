"""Candidate plans for Foresight to compare, at most five (Spec 6.5.3)."""

from samanvay.core.belief import BeliefState
from samanvay.core.constants import MAX_CANDIDATES, SMOKE_RISK_ONSET
from samanvay.core.models import PriorityClass, Task, TaskStatus, TaskType
from samanvay.core.plans import CURRENT, AgentStart, Plan, RouteMode, Schedule
from samanvay.core.registry import is_air
from samanvay.w2.auction import Allocation, Auctioneer
from samanvay.w2.routing import MapView, SmokeOutlook


class PlanBuilder:
    """Builds candidates from one belief snapshot."""

    def __init__(
        self,
        belief: BeliefState,
        starts: dict[str, AgentStart],
        pins: dict[str, str] | None = None,
        standing: dict[str, Schedule] | None = None,
    ) -> None:
        self.belief = belief
        self.starts = starts
        self.pins = pins or {}  # Tasks the operator gave to a named agent
        self.standing = standing or {}  # Agents outside the auction: the relay, silent agents
        self.auctioneer = Auctioneer(belief, starts)
        self._smoke = SmokeOutlook(belief)
        self._views: dict[RouteMode, MapView] = {}

    def view(self, mode: RouteMode) -> MapView:
        if mode not in self._views:
            self._views[mode] = MapView(self.belief, mode, self._smoke)
        return self._views[mode]

    def views(self, modes: dict[str, RouteMode]) -> dict[str, MapView]:
        return {aid: self.view(modes.get(aid, "standard")) for aid in self.starts}

    def open_tasks(self, assigned: dict[str, list[str]], held: set[str]) -> list[Task]:
        """Unfinished tasks nobody holds, whose dependencies are met."""
        taken = held | {tid for queue in assigned.values() for tid in queue}
        done = {TaskStatus.COMPLETED, TaskStatus.SHED, TaskStatus.FAILED}
        return [
            t
            for t in self.belief.tasks.values()
            if t.status not in done
            and not t.shed
            and t.id not in taken
            and t.type in (TaskType.SEARCH, TaskType.VERIFY, TaskType.DELIVER)
            and all(self.belief.tasks[d].status in done for d in t.depends_on if d in self.belief.tasks)
        ]

    def _plan(
        self, plan_id: str, summary: str, result: Allocation, modes: dict[str, RouteMode], shed: list[str] | None = None
    ) -> Plan:
        schedules = {**result.schedules, **self.standing}
        return Plan(plan_id, summary, result.queues, schedules, dict(modes), result.bids, result.unassigned, shed or [])

    def current(self, queues: dict[str, list[str]], modes: dict[str, RouteMode]) -> Plan:
        """The committed plan, with nothing added."""
        result = Allocation(queues={}, schedules={})
        for aid in self.starts:
            kept, schedule = self.auctioneer.feasible_queue(aid, queues.get(aid, []), self.views(modes)[aid])
            result.queues[aid], result.schedules[aid] = kept, schedule
        return self._plan(CURRENT, "Every agent keeps its tasks and their order", result, modes)

    def repair(self, queues: dict[str, list[str]], modes: dict[str, RouteMode], held: set[str]) -> Plan:
        """Keep every commitment and place only the open tasks."""
        result = self.auctioneer.run(queues, self.open_tasks(queues, held), self.views(modes))
        return self._plan(
            "P-repair", "Agents keep their tasks. Open ones go to whoever serves them best", result, modes
        )

    def resolve(
        self,
        plan_id: str,
        summary: str,
        queues: dict[str, list[str]],
        modes: dict[str, RouteMode],
        held: set[str],
        drop: set[str] | None = None,
    ) -> Plan:
        """Auction everything again, except work an agent is in the middle of."""
        fixed: dict[str, list[str]] = {}
        for aid, start in self.starts.items():
            queue = queues.get(aid, [])
            keep = queue[:1] == [start.dwelling_on] if start.dwelling_on else False
            head = queue[:1] if keep else []
            fixed[aid] = head + [t for t in queue if self.pins.get(t) == aid and t not in head]
        open_tasks = [t for t in self.open_tasks(fixed, held) if t.id not in (drop or set())]
        result = self.auctioneer.run(fixed, open_tasks, self.views(modes))
        return self._plan(plan_id, summary, result, modes, sorted(drop or set()))

    def _smoke_matters(self, plan: Plan) -> bool:
        worst = self._smoke.worst
        return any(
            is_air(s.type_id) and any(worst[y, x] >= SMOKE_RISK_ONSET / 2 for x, y in s.route)
            for aid, s in plan.schedules.items()
            if aid in self.starts
        )

    def recipe(self, plan_id: str, queues: dict[str, list[str]], modes: dict[str, RouteMode], held: set[str]) -> Plan:
        """Build one named candidate from the present state."""
        fresh: dict[str, RouteMode]
        if plan_id == "P-repair":
            return self.repair(queues, modes, held)
        if plan_id == "P-clear":
            fresh = dict.fromkeys(self.starts, "clear")
            return self.resolve(
                plan_id, "All tasks handed out again, drones kept clear of the smoke", queues, fresh, held
            )
        if plan_id == "P-direct":
            fresh = dict.fromkeys(self.starts, "direct")
            return self.resolve(
                plan_id, "All tasks handed out again, by the shortest way past the smoke", queues, fresh, held
            )
        fresh = dict.fromkeys(self.starts, "standard")
        if plan_id == "P-resolve":
            return self.resolve(plan_id, "All tasks handed out again from scratch", queues, fresh, held)
        if plan_id == "P-shed":
            spare = {t.id for t in self.open_tasks({}, held) if t.priority_class == PriorityClass.P3}
            return self.resolve(plan_id, "Search dropped, only rescues served", queues, fresh, held, spare)
        return self.current(queues, modes)

    def candidates(self, queues: dict[str, list[str]], modes: dict[str, RouteMode], held: set[str]) -> list[Plan]:
        """Distinct plans, the current one first."""
        repair = self.repair(queues, modes, held)
        names = ["P-resolve"]
        missed = any(self.belief.tasks[t].priority_class == PriorityClass.P1 for t in repair.unassigned)
        if missed or self._smoke_matters(repair):
            names += ["P-clear", "P-direct"]
        if missed:
            names.append("P-shed")
        plans = [self.current(queues, modes), repair]
        plans += [self.recipe(name, queues, modes, held) for name in names]
        distinct: list[Plan] = []
        seen: set[tuple[object, ...]] = set()
        for plan in plans:
            if plan.signature() not in seen:
                seen.add(plan.signature())
                distinct.append(plan)
        return distinct[:MAX_CANDIDATES]
