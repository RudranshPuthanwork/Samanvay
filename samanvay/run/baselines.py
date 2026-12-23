"""Other ways to plan the same mission, for a fair comparison (Spec 10.2).

Every planner here faces the same world with the same knowledge. Message handling, route
planning, the relay and the safety shield are shared, so a difference in the result comes
from how the work is handed out and from nothing else.

- ``B0``: each task goes once to the nearest capable agent and is never moved
- ``B1``: the nearest capable agent, everything handed out again at every event
- ``B2``: the auction with local repair, without Foresight, leases or escalation
- ``B3``: a routing optimiser (OR-Tools) solves the whole problem again every 30 s
- ``E-thr`` and ``E-util``: SAMANVAY with another rule for when to ask a person
"""

from collections.abc import Callable
from importlib import import_module
from typing import Any, Final

from samanvay.core.constants import FORESIGHT_EPOCH_S, MAX_QUEUE
from samanvay.core.energy import travel
from samanvay.core.grid import octile
from samanvay.core.models import PriorityClass, TaskType
from samanvay.core.plans import Plan
from samanvay.core.registry import STANDARD_AGENT_TYPES
from samanvay.core.setup import MissionSetup
from samanvay.core.zones import PRACTICE
from samanvay.run.mission import MIN_EPOCH_GAP_S, Mission
from samanvay.w2.auction import Allocation
from samanvay.w2.candidates import PlanBuilder
from samanvay.w4.foresight import classify_by_confidence, classify_by_utility

PLANNERS: Final[dict[str, str]] = {
    "S": "SAMANVAY",
    "B0": "Nearest agent, fixed",
    "B1": "Nearest agent, re-planned",
    "B2": "Auction, no Foresight",
    "B3": "Routing optimiser",
    "E-thr": "Ask when confidence is low",
    "E-util": "Ask when the margin is small",
}


def nearest_capable(
    builder: PlanBuilder, queues: dict[str, list[str]], held: set[str], modes: dict[str, Any]
) -> Allocation:
    """Append each open task to the nearest agent that can do it, rescues first."""
    views = builder.views(modes)
    out = Allocation(queues={}, schedules={})
    for aid in builder.starts:
        out.queues[aid], out.schedules[aid] = builder.auctioneer.feasible_queue(aid, queues.get(aid, []), views[aid])
    open_tasks = sorted(builder.open_tasks(out.queues, held), key=lambda t: (t.priority_class.value, t.id))
    # Searching goes to whoever is closest to a block, one block at a time.
    while open_tasks:
        best: tuple[float, str, str] | None = None
        first = open_tasks[0].priority_class
        for task in (t for t in open_tasks if t.priority_class == first):
            for aid, start in builder.starts.items():
                if not set(task.requires) <= STANDARD_AGENT_TYPES[start.type].capabilities:
                    continue
                if first == PriorityClass.P3 and len(out.queues[aid]) >= MAX_QUEUE:
                    continue
                key = (octile(start.pos, task.location) + 1000.0 * len(out.queues[aid]), task.id, aid)
                if first != PriorityClass.P3:
                    key = (octile(start.pos, task.location), task.id, aid)
                if best is None or key < best:
                    best = key
        if best is None:
            rest = [t for t in open_tasks if t.priority_class == first]
        else:
            _, tid, aid = best
            rest = [t for t in open_tasks if t.id == tid]
            schedule = builder.auctioneer.schedule(aid, [*out.queues[aid], tid], views[aid])
            if schedule is not None:
                out.queues[aid].append(tid)
                out.schedules[aid] = schedule
        out.unassigned += [t.id for t in rest if all(t.id not in q for q in out.queues.values())]
        open_tasks = [t for t in open_tasks if t not in rest]
    return out


class _Baseline(Mission):
    """A mission planned without Foresight: no forecast, and no question to the operator."""

    name = ""
    every_s = FORESIGHT_EPOCH_S

    def __init__(self, family: str = "F1", seed: int = 42, zone: str = PRACTICE, setup: MissionSetup | None = None):
        super().__init__(family, seed, zone, setup)
        self.planner = self.name

    def _allocate(self, builder: PlanBuilder, held: set[str], fresh: bool) -> Plan:
        raise NotImplementedError

    def _plan(self, trigger: int | None) -> None:
        t = self.belief.t
        due = t - self._last_epoch_t >= self.every_s
        event = (trigger is not None or self._replan_now) and t - self._last_epoch_t >= MIN_EPOCH_GAP_S
        if due or event:
            self._last_epoch_t = t
            self._replan_now = False
            self._hand_out(fresh=True)
        elif t % MIN_EPOCH_GAP_S == 0 and self._idle_hands():
            self._hand_out(fresh=False)

    def _repair(self, trigger: int | None) -> None:
        self._hand_out(fresh=False)

    def _hand_out(self, fresh: bool) -> None:
        held = self.dispatch.sync_queues()
        builder = self._builder()
        plan = self._allocate(builder, held, fresh)
        plan.schedules.update(builder.standing)
        self._commit(plan, builder)

    def _simple(self, builder: PlanBuilder, held: set[str], queues: dict[str, list[str]]) -> Plan:
        result = nearest_capable(builder, queues, held, {})
        return Plan(self.name, self.name, result.queues, result.schedules, {}, unassigned=result.unassigned)


class NearestFixed(_Baseline):
    name = "B0"
    silence_rule = "keep"

    def _allocate(self, builder: PlanBuilder, held: set[str], fresh: bool) -> Plan:
        return self._simple(builder, held, self._queues(builder))


class NearestReplanned(_Baseline):
    name = "B1"
    silence_rule = "release"

    def _allocate(self, builder: PlanBuilder, held: set[str], fresh: bool) -> Plan:
        queues = self._queues(builder)
        if fresh:
            queues = {
                aid: queue[:1] if queue[:1] == [builder.starts[aid].dwelling_on] else []
                for aid, queue in queues.items()
            }
        return self._simple(builder, held, queues)


class AuctionOnly(_Baseline):
    name = "B2"
    silence_rule = "keep"

    def _allocate(self, builder: PlanBuilder, held: set[str], fresh: bool) -> Plan:
        return builder.repair(self._queues(builder), {}, held)


class RoutingOptimiser(_Baseline):
    """Prize-collecting vehicle routing with prizes that shrink over time (Spec 10.2)."""

    name = "B3"
    silence_rule = "leases"

    def _allocate(self, builder: PlanBuilder, held: set[str], fresh: bool) -> Plan:
        queues = self._queues(builder)
        if fresh:
            queues = self._solve(builder, queues, held)
        # Whatever the optimiser left out, or what turns out not to fit a battery, is auctioned.
        return builder.repair(queues, {}, held)

    def _solve(self, builder: PlanBuilder, queues: dict[str, list[str]], held: set[str]) -> dict[str, list[str]]:
        fixed = {aid: q[:1] if q[:1] and q[0] == builder.starts[aid].dwelling_on else [] for aid, q in queues.items()}
        tasks = builder.open_tasks(fixed, held)
        search = [t for t in tasks if t.type == TaskType.SEARCH]
        tasks = [t for t in tasks if t.type != TaskType.SEARCH] + builder.auctioneer.shortlist(search)
        agents = list(builder.starts)
        if not tasks or not agents:
            return fixed
        from samanvay.run.routing_optimiser import solve_routes

        t0 = self.belief.t
        wind = (self.belief.wind_deg, self.belief.wind_mps)
        value = builder.auctioneer.valuer.value
        work: list[list[int]] = []
        for aid in agents:
            type_id = builder.starts[aid].type
            work.append(
                [round(travel(type_id, t.waypoints, 0, *wind)[0]) if t.type == TaskType.SEARCH else 25 for t in tasks]
            )
        routes = solve_routes(
            starts=[builder.starts[a].pos for a in agents],
            types=[builder.starts[a].type for a in agents],
            kits=[STANDARD_AGENT_TYPES[builder.starts[a].type].payload_capacity for a in agents],
            entries=[t.waypoints[0] if t.waypoints else t.location for t in tasks],
            exits=[t.waypoints[-1] if t.waypoints else t.location for t in tasks],
            requires=[set(t.requires) for t in tasks],
            delivers=[t.type == TaskType.DELIVER for t in tasks],
            work_s=work,
            value_now=[value(t, t0) for t in tasks],
            value_later=[value(t, t0 + 600.0) for t in tasks],
        )
        return {aid: fixed[aid] + [tasks[i].id for i in route] for aid, route in zip(agents, routes)}


class AskByConfidence(Mission):
    """The rule of the first design: ask whenever the lowest score is under one half."""

    classifier = staticmethod(classify_by_confidence)
    planner = "E-thr"


class AskByUtility(Mission):
    """One weighted score; ask when the best option is not clearly ahead of the next."""

    classifier = staticmethod(classify_by_utility)
    planner = "E-util"


_MISSIONS: Final[dict[str, Callable[..., Mission]]] = {
    "S": Mission,
    "B0": NearestFixed,
    "B1": NearestReplanned,
    "B2": AuctionOnly,
    "B3": RoutingOptimiser,
    "E-thr": AskByConfidence,
    "E-util": AskByUtility,
}


def make_mission(
    planner: str, family: str, seed: int, zone: str = PRACTICE, setup: MissionSetup | None = None
) -> Mission:
    """A mission planned the named way."""
    if planner not in _MISSIONS:
        raise ValueError(f"There is no planner {planner!r}. Available: {', '.join(PLANNERS)}")
    if planner == "B3":
        import_module("ortools.constraint_solver.pywrapcp")  # Missing in a browser. Say so now, not mid-mission
    return _MISSIONS[planner](family, seed, zone, setup)
