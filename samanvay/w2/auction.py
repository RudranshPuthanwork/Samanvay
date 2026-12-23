"""Regret auction with cheapest insertion (Spec 6.3.3; Koenig et al. 2006)."""

import math
from collections.abc import Iterable
from dataclasses import dataclass, field

from samanvay.core.belief import BeliefState
from samanvay.core.constants import MAX_OPEN_SEARCH, MAX_QUEUE
from samanvay.core.grid import Cell, octile
from samanvay.core.models import PriorityClass, Task, TaskType
from samanvay.core.plans import AgentStart, Bid, Schedule
from samanvay.core.registry import STANDARD_AGENT_TYPES
from samanvay.w2.routing import MapView
from samanvay.w2.schedule import build_schedule, return_schedule
from samanvay.w2.value import Valuer

# Ties in value are common for search tasks. A little less travel settles them.
_TIME_TIEBREAK = 1e-6


@dataclass
class Allocation:
    queues: dict[str, list[str]]
    schedules: dict[str, Schedule]
    bids: list[Bid] = field(default_factory=list)
    unassigned: list[str] = field(default_factory=list)


class Auctioneer:
    """Allocates tasks against one belief. Caches paths across auctions on the same map."""

    def __init__(self, belief: BeliefState, starts: dict[str, AgentStart]) -> None:
        self._belief = belief
        self.starts = starts
        self.valuer = Valuer(belief)
        self._paths: dict[object, list[Cell]] = {}

    def schedule(self, agent_id: str, queue: list[str], view: MapView) -> Schedule | None:
        start = self.starts[agent_id]
        if not queue:
            return return_schedule(start, view) or self._stay(start)
        tasks = [self._belief.tasks[tid] for tid in queue]
        return build_schedule(start, tasks, view, self.valuer, self._paths)

    @staticmethod
    def _stay(start: AgentStart) -> Schedule:
        """No way home right now: wait in place."""
        return Schedule(start.id, start.type, times=[start.t], cells=[start.pos], charge=[0.0])

    def feasible_queue(self, agent_id: str, queue: list[str], view: MapView) -> tuple[list[str], Schedule]:
        """Drop tasks from an existing queue until it can be carried out."""
        kept: list[str] = []
        schedule = self.schedule(agent_id, [], view)
        assert schedule is not None
        for tid in queue:
            longer = self.schedule(agent_id, [*kept, tid], view)
            if longer is not None:
                kept.append(tid)
                schedule = longer
        return kept, schedule

    def _best_insertion(
        self, agent_id: str, task: Task, queue: list[str], current: Schedule, view: MapView
    ) -> tuple[float, int, Schedule] | None:
        start = self.starts[agent_id]
        first = 1 if start.dwelling_on is not None and queue[:1] == [start.dwelling_on] else 0
        # A new search block never interrupts the one being swept.
        if task.type == TaskType.SEARCH:
            first = max(first, min(1, len(queue)))
        best: tuple[float, int, Schedule] | None = None
        for i in range(first, len(queue) + 1):
            schedule = self.schedule(agent_id, [*queue[:i], task.id, *queue[i:]], view)
            if schedule is None:
                continue
            gain = schedule.value - current.value - _TIME_TIEBREAK * (schedule.end_t - current.end_t)
            if best is None or gain > best[0]:
                best = (gain, i, schedule)
        return best

    def run(
        self,
        queues: dict[str, list[str]],
        open_tasks: Iterable[Task],
        views: dict[str, MapView],
        max_queue: int = MAX_QUEUE,
    ) -> Allocation:
        """Insert open tasks into the queues, committed rescues first, then checks, then search."""
        out = Allocation(queues={}, schedules={})
        open_list = list(open_tasks)
        for aid in self.starts:
            kept, schedule = self.feasible_queue(aid, queues.get(aid, []), views[aid])
            out.queues[aid], out.schedules[aid] = kept, schedule
            dropped = [t for t in queues.get(aid, []) if t not in kept]
            open_list += [self._belief.tasks[t] for t in dropped]
        for priority in PriorityClass:
            batch = [t for t in open_list if t.priority_class == priority]
            if priority == PriorityClass.P3:
                batch = self._shortlist(batch)
            self._run_class(batch, out, views, max_queue if priority == PriorityClass.P3 else 99)
        return out

    def _shortlist(self, tasks: list[Task]) -> list[Task]:
        """Search blocks worth bidding on now: most expected finds, near an agent."""
        searchers = [
            s.pos for s in self.starts.values() if "aerial_search" in STANDARD_AGENT_TYPES[s.type].capabilities
        ]

        def worth(task: Task) -> float:
            near = min((octile(p, task.location) for p in searchers), default=0.0)
            return self.valuer.value(task, 0.0) / (30.0 + near)

        return sorted(tasks, key=lambda t: (-worth(t), t.id))[:MAX_OPEN_SEARCH]

    def _run_class(self, batch: list[Task], out: Allocation, views: dict[str, MapView], max_queue: int) -> None:
        offers: dict[tuple[str, str], tuple[float, int, Schedule] | None] = {}
        open_tasks = {t.id: t for t in batch}
        while open_tasks:
            chosen: tuple[float, float, str, list[tuple[float, str]]] | None = None
            for tid, task in open_tasks.items():
                bids = []
                for aid in self.starts:
                    if len(out.queues[aid]) >= max_queue:
                        continue
                    if (aid, tid) not in offers:
                        offers[aid, tid] = self._best_insertion(
                            aid, task, out.queues[aid], out.schedules[aid], views[aid]
                        )
                    offer = offers[aid, tid]
                    if offer is not None:
                        bids.append((offer[0], aid))
                if not bids:
                    continue
                bids.sort(key=lambda bid: (-bid[0], bid[1]))
                regret = bids[0][0] - bids[1][0] if len(bids) > 1 else math.inf
                if chosen is None or (regret, bids[0][0]) > chosen[:2]:
                    chosen = (regret, bids[0][0], tid, bids)
            if chosen is None:
                break
            _, gain, tid, bids = chosen
            winner = bids[0][1]
            offer = offers[winner, tid]
            assert offer is not None
            _, index, schedule = offer
            out.queues[winner].insert(index, tid)
            out.schedules[winner] = schedule
            runner_up = bids[1] if len(bids) > 1 else None
            out.bids.append(
                Bid(
                    task_id=tid,
                    agent_id=winner,
                    gain=gain,
                    done_t=schedule.done_t[tid],
                    runner_up=runner_up[1] if runner_up else None,
                    runner_up_gain=runner_up[0] if runner_up else None,
                )
            )
            del open_tasks[tid]
            offers = {key: offer for key, offer in offers.items() if key[0] != winner}
        out.unassigned += list(open_tasks)
