"""One mission from objective to debrief (Spec 5.4).

``Mission.step`` advances one simulated second: the world moves, messages arrive, the plan
is checked against what they say, and the safety shield has the last word. Everything an
operator does goes through a method here and is recorded, so a run can be replayed.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

import numpy as np

from samanvay.core.belief import BeliefState
from samanvay.core.constants import (
    FORESIGHT_EPOCH_S,
    FORESIGHT_N_ROLLOUTS,
    PLUME_UPDATE_S,
    RELAY_REPLAN_S,
    SILENCE_RETURN_FACTOR,
)
from samanvay.core.crypto import DecisionLogger
from samanvay.core.energy import reserve_at
from samanvay.core.grid import Cell, straight_cells
from samanvay.core.messages import AgentMessage
from samanvay.core.models import (
    DecisionClassification,
    DecisionKind,
    DecisionRecord,
    Event,
    EventOrigin,
    EventType,
    Forecast,
    MissionPhaseName,
    MissionSpec,
    OperatorChoice,
    PolicyConfig,
    PriorityClass,
    Task,
    TaskStatus,
    TaskType,
)
from samanvay.core.plans import CURRENT, AgentStart, Plan
from samanvay.core.registry import STANDARD_AGENT_TYPES, is_air, is_relay
from samanvay.core.setup import MissionSetup
from samanvay.core.zones import PRACTICE
from samanvay.run.dispatch import OFF_DUTY, Dispatcher
from samanvay.run.intake import FINISHED, Intake, task_name
from samanvay.sim.simulator import Simulator, SurvivorOutcome, TickReport
from samanvay.w1.grammar import ParseResult, parse_mission_objective
from samanvay.w2.candidates import PlanBuilder
from samanvay.w2.routing import MapView
from samanvay.w2.schedule import build_schedule, relay_schedule
from samanvay.w2.search import SECTOR_BOUNDS, expected_survivors, generate_search_tasks
from samanvay.w3.queue import CommsQueue
from samanvay.w3.relay import place_relay
from samanvay.w4.foresight import Classifier, classify, run_foresight
from samanvay.w5.escalation import EscalationManager, Resolution, default_option
from samanvay.w5.shield import SafetyShield, Violation
from samanvay.w6.events import event_text
from samanvay.w6.templates import agent_name, explain, plan_name

RELAY_WINDOW_S = 300.0
PUBLIC_SOURCES = {
    EventType.AFTERSHOCK: "seismograph",
    EventType.FLOOD_RISE: "river gauge",
    EventType.WEATHER_CHANGE: "weather station",
}
MIN_EPOCH_GAP_S = 5.0
NOTICE_SILENCE_S = 5.0
SHIELD_QUIET_S = 20.0  # The same limit on the same agent is logged once per episode
GHOST_ROUTE_S = 20.0  # How long the console shows a replaced route
WORTH_SEARCHING = 0.02  # Expected survivors below which a block is not swept again


class RequestError(ValueError):
    """An operator request that cannot be carried out. The message is shown to the operator."""


@dataclass
class StepResult:
    """What happened during one step, for whoever is watching."""

    events: list[Event] = field(default_factory=list)
    decisions: list[DecisionRecord] = field(default_factory=list)
    forecast: Forecast | None = None
    escalation_changed: bool = False
    report: TickReport | None = None
    sent: list[AgentMessage] = field(default_factory=list)


def covers(polygon: list[Cell], cell: Cell) -> bool:
    """Whether the outline goes round a cell, or over it. Exact, and free of libraries the browser lacks.

    It counts how often the outline winds round the cell. An outline that crosses itself then
    closes everything it goes round, such as both halves of an eight and the middle of a star.
    """
    (ax, ay), (px, py) = polygon[0], cell
    if all((bx - ax) * (cy - ay) == (cx - ax) * (by - ay) for bx, by in polygon for cx, cy in polygon):
        return False  # The corners are on one line and enclose nothing
    winds = 0
    for (x1, y1), (x2, y2) in zip(polygon, [*polygon[1:], polygon[0]], strict=True):
        side = (x2 - x1) * (py - y1) - (px - x1) * (y2 - y1)
        if side == 0 and min(x1, x2) <= px <= max(x1, x2) and min(y1, y2) <= py <= max(y1, y2):
            return True
        if y1 <= py < y2 and side > 0:
            winds += 1
        elif y2 <= py < y1 and side < 0:
            winds -= 1
    return winds != 0


class Mission:
    """The mission brain and the simulated world it works against."""

    planner = "S"  # Other planners, for comparison, are in ``run.baselines``
    classifier: Classifier = staticmethod(classify)
    # What happens to the work of a silent agent: its leases run down, it is released at
    # once, or it is kept until the agent is given up.
    silence_rule: Literal["leases", "release", "keep"] = "leases"
    n_rollouts = FORESIGHT_N_ROLLOUTS

    def __init__(
        self, family: str = "F1", seed: int = 42, zone: str = PRACTICE, setup: MissionSetup | None = None
    ) -> None:
        self.family, self.seed, self.zone = family, seed, zone
        self.setup = setup or MissionSetup()
        self.sim = Simulator.create(family, seed, zone, self.setup)
        self.belief = self.sim.initial_belief()
        self.relay_id = next((aid for aid, a in self.belief.agents.items() if is_relay(a.type)), None)
        self.phase: MissionPhaseName = "awaiting"
        self.objective = ""
        self.parsed: ParseResult | None = None
        self.policy = PolicyConfig()
        self.inputs: list[dict[str, Any]] = []
        self.events: list[Event] = []
        self.log = DecisionLogger()
        self.intake = Intake(self.belief, self._emit_simulated)
        self.dispatch = Dispatcher(self.belief, self.sim, self.intake.progress)
        self.queue = CommsQueue()
        self.escalations = EscalationManager()
        self.forecast: Forecast | None = None
        self.outcomes: list[SurvivorOutcome] = []
        self._epoch = 0
        self._last_epoch_t = -math.inf
        self._search_round = 1
        self._pins: dict[str, str] = {}
        self._silent_since: dict[str, float] = {}
        self._expected_silence: set[str] = set()
        self._reported_silent: set[str] = set()
        self._episodes: dict[tuple[str, str], float] = {}
        self._ghosts: dict[str, float] = {}
        self._relay_post: Cell | None = None
        self._relay_due = 0.0
        self._settled: set[str] | None = None  # Rescues open when a value question was last answered
        self._asked: tuple[Forecast, set[str]] | None = None
        self._order_count = 0
        self._replan_now = False
        self._origin_override: EventOrigin | None = None
        self._injected_faults: dict[str, EventOrigin] = {}
        self._result = StepResult()
        # Called with every forecast. The evaluation uses it to look back at each decision.
        self.observer: Callable[[BeliefState, list[Plan], Forecast], None] | None = None

    # ================================================================== operator

    def _record(self, kind: str, **data: Any) -> None:
        self.inputs.append({"t": self.belief.t, "input": kind, **data})

    def submit(self, objective: str) -> ParseResult:
        """Parse an objective. Nothing launches until it is confirmed."""
        if self.phase not in ("awaiting", "proposed"):
            raise RequestError("The mission is already under way. Reset to start another.")
        self._record("submit", objective=objective)
        self.objective = objective.strip()
        self.parsed = parse_mission_objective(objective)
        self.phase = "proposed" if self.parsed.spec is not None else "awaiting"
        return self.parsed

    @property
    def spec(self) -> MissionSpec | None:
        return self.parsed.spec if self.parsed else None

    def confirm(self) -> None:
        """Launch the proposed mission."""
        if self.phase != "proposed" or self.spec is None:
            raise RequestError("There is no parsed mission to confirm.")
        self._record("confirm")
        tasks: list[Task] = []
        for phase in self.spec.phases:
            if phase.asr == 1:
                tasks += generate_search_tasks(list(SECTOR_BOUNDS), 1)
            elif phase.asr == 2:
                tasks += generate_search_tasks(
                    phase.sectors, 2, round_no=2 if tasks else 1, depends_on=[t.id for t in tasks]
                )
                self._search_round = 2 if tasks and tasks[0].id.endswith("r1") else 1
            else:
                self.intake.deliver_enabled = True
        self.belief.tasks.update({t.id: t for t in tasks})
        self.phase = "running"
        self._emit(EventType.MISSION_STARTED, {}, "operator", EventOrigin.SIMULATED)

    def end(self) -> list[SurvivorOutcome]:
        """Close the mission and open the debrief. Only now is the truth released."""
        if self.phase == "ended":
            return self.outcomes
        if self.phase != "running":
            raise RequestError("No mission is running.")
        self._record("end")
        self.phase = "ended"
        self.escalations.withdraw()
        self._result.escalation_changed = True
        self._emit(EventType.MISSION_ENDED, {}, "operator", EventOrigin.SIMULATED)
        self.outcomes = self.sim.debrief()
        return self.outcomes

    def _require_running(self) -> None:
        if self.phase != "running":
            raise RequestError("Start a mission first.")

    def _agent(self, agent_id: str | None) -> str:
        if agent_id not in self.belief.agents:
            raise RequestError(f"There is no agent called {agent_id}.")
        return agent_id

    def inject(
        self,
        event_type: EventType,
        origin: EventOrigin = EventOrigin.OPERATOR_INJECTED,
        cell: Cell | None = None,
        agent_id: str | None = None,
        duration_s: float = 60.0,
        wind_deg: float | None = None,
        wind_mps: float | None = None,
    ) -> None:
        """Make something go wrong on purpose."""
        self._require_running()
        needs_cell = event_type in (EventType.AFTERSHOCK, EventType.DETECTION)
        needs_agent = event_type in (EventType.COMMS_LOSS, EventType.BATTERY_FAULT, EventType.AGENT_FAILURE)
        if needs_cell and cell is None:
            raise RequestError("Choose a cell on the map for this event.")
        if needs_agent:
            self._agent(agent_id)
        self._record(
            "inject",
            event_type=event_type.value,
            origin=origin.value,
            cell=cell,
            agent_id=agent_id,
            duration_s=duration_s,
            wind_deg=wind_deg,
            wind_mps=wind_mps,
        )
        params: dict[str, Any] = {}
        if event_type == EventType.DETECTION:
            assert cell is not None
            x, y = cell
            # A report from a bystander: worth a check, not worth a drone full of kits yet.
            posterior = max(0.5, float(self.belief.search_prior[y, x]))
            self.belief.search_prior[y, x] = posterior
            self._origin_override = origin
            try:
                self.intake.report_detection(cell, posterior, "operator")
            finally:
                self._origin_override = None
            return
        if event_type == EventType.AFTERSHOCK:
            assert cell is not None
            if self.belief.terrain_at(cell) == "base" or max(abs(cell[0] - 2), abs(cell[1] - 2)) <= 3:
                raise RequestError("The base cannot be hit. Choose a cell further away.")
            params["cell"] = cell
            # Whoever reported the tremor saw this cell fall. The rest has to be found.
            if self.belief.set_terrain(cell, "rubble"):
                self.intake.new_rubble.add(cell)
        elif event_type == EventType.WEATHER_CHANGE:
            params["wind_deg"] = self.belief.wind_deg if wind_deg is None else wind_deg
            params["wind_mps"] = self.belief.wind_mps if wind_mps is None else wind_mps
        else:
            assert agent_id is not None
            params["agent_id"] = agent_id
            if event_type == EventType.COMMS_LOSS:
                params["duration_s"] = duration_s
                if self.belief.agents[agent_id].connected:
                    self._expected_silence.add(agent_id)
                    self._emit(EventType.COMMS_LOSS, params, "operator", origin)
            self._injected_faults[agent_id] = origin
        self.sim.inject(event_type, params, origin)

    def set_policy(self, policy: PolicyConfig) -> None:
        self._record("policy", policy=policy.model_dump(mode="json"))
        self.policy = policy
        self._settled = None
        rate = policy.exchange_rate_agent_loss_vs_esa
        facts: dict[str, Any] = {"template": "policy_set"} | ({} if rate is None else {"rate": rate})
        self._decide(DecisionKind.POLICY_SET, DecisionClassification.POLICY, facts)

    def set_no_fly(self, polygon: list[Cell]) -> None:
        """Add a zone no agent may enter."""
        self._require_running()
        cells = [
            (x, y)
            for y in range(self.belief.grid_size[1])
            for x in range(self.belief.grid_size[0])
            if covers(polygon, (x, y))
        ]
        if not cells:
            raise RequestError("The zone covers no cells.")
        if any(self.belief.terrain_at(c) == "base" or max(abs(c[0] - 2), abs(c[1] - 2)) <= 1 for c in cells):
            raise RequestError("The zone cannot cover the base.")
        self._record("no_fly", polygon=polygon)
        for x, y in cells:
            self.belief.no_fly[y, x] = True
        self.belief.terrain_version += 1
        self._replan_now = True

    def command(self, agent_id: str, target: Cell) -> bool:
        """Order an agent to a cell. The shield may refuse. Returns whether it was accepted."""
        self._require_running()
        aid = self._agent(agent_id)
        agent = self.belief.agents[aid]
        if agent.status in OFF_DUTY:
            raise RequestError(f"{agent_name(aid)} is out of action.")
        if not agent.connected:
            raise RequestError(f"{agent_name(aid)} is out of contact.")
        self._record("command", agent_id=aid, target=target)
        view = MapView(self.belief, "direct")
        # Drones are judged on the line the operator asked for, not on a detour round the smoke.
        path = (
            straight_cells(agent.pos, target) if is_air(agent.type) else view.router(agent.type).path(agent.pos, target)
        )
        shield = SafetyShield(self.belief)
        violation = shield.check_route(agent, path, horizon_s=math.inf)
        if not path:
            violation = Violation(aid, "I6", "reject", target)
        where = f"cell {target[0]}, {target[1]}"
        if violation is not None:
            self._log_shield(violation, refused_order=True, where=where)
            return False
        self._order_count += 1
        name = f"order-{self._order_count}"
        self.dispatch.release_all(aid)
        if not self.dispatch.go_to(aid, name, path, view.router(agent.type)):
            raise RequestError(f"{agent_name(aid)} did not acknowledge the order.")
        self.dispatch.orders[aid] = name
        seconds, _ = view.profile(agent.type, path, agent.payload.kits)
        self._decide(
            DecisionKind.OPERATOR_ORDER,
            DecisionClassification.POLICY,
            {"template": "order", "agent": agent_name(aid), "task": where, "eta_s": round(seconds[-1], 1)},
            agents=[aid],
            cells=[target],
        )
        return True

    def assign(self, task_id: str, agent_id: str) -> None:
        """Give a task to a named agent, ahead of everything else it has."""
        self._require_running()
        aid = self._agent(agent_id)
        task = self.belief.tasks.get(task_id)
        if task is None or task.status in FINISHED:
            raise RequestError("That task is not open.")
        agent = self.belief.agents[aid]
        if agent.status in OFF_DUTY or not agent.connected:
            raise RequestError(f"{agent_name(aid)} cannot be reached.")
        violation = SafetyShield.check_task(agent, task)
        if violation is not None:
            self._record("assign", task_id=task_id, agent_id=aid)
            self._log_shield(violation, refused_order=True, where=task_name(task))
            return
        builder = self._builder()
        if aid not in builder.starts:
            raise RequestError(f"{agent_name(aid)} is not taking tasks now.")
        view = builder.view(self.dispatch.modes.get(aid, "standard"))
        schedule = build_schedule(builder.starts[aid], [task], view, builder.auctioneer.valuer)
        if schedule is None:
            raise RequestError(f"{agent_name(aid)} cannot reach that and get home.")
        self._record("assign", task_id=task_id, agent_id=aid)
        previous = task.assigned_to
        self._pins[task_id] = aid
        queues = {a: [t for t in q if t != task_id] for a, q in self.dispatch.queues.items()}
        queues[aid] = [task_id, *queues[aid]]
        self.dispatch.sync_queues()
        plan = builder.current({a: queues[a] for a in builder.starts}, self.dispatch.modes)
        self._commit(plan, builder)
        facts: dict[str, Any] = {
            "template": "reassign",
            "agent": agent_name(aid),
            "task": task_name(task),
            "previous": agent_name(previous) if previous else "nobody",
            "eta_s": round(schedule.done_t[task_id] - self.belief.t, 1),
        }
        self._decide(DecisionKind.REASSIGN, DecisionClassification.POLICY, facts, agents=[aid], cells=[task.location])

    def respond(self, escalation_id: int, option: str) -> None:
        """Answer the open question."""
        try:
            resolution = self.escalations.respond(escalation_id, option, self.belief.t)
        except ValueError as error:
            raise RequestError(str(error)) from error
        self._record("respond", escalation_id=escalation_id, option=option)
        self._resolve(resolution)

    # ================================================================== records

    def _emit(self, kind: EventType, data: dict[str, Any], source: str, origin: EventOrigin) -> int:
        event = Event(
            id=len(self.events) + 1,
            t=self.belief.t,
            type=kind,
            source=source,
            data=data,
            origin=origin,
            text=event_text(kind, data),
        )
        self.events.append(event)
        self._result.events.append(event)
        return event.id

    def _emit_simulated(self, kind: EventType, data: dict[str, Any], source: str) -> int:
        origin = self._origin_override or EventOrigin.SIMULATED
        if kind in (EventType.BATTERY_FAULT, EventType.AGENT_FAILURE):
            origin = self._injected_faults.pop(source, origin)
        return self._emit(kind, data, source, origin)

    def _decide(
        self,
        kind: DecisionKind,
        classification: DecisionClassification,
        facts: dict[str, Any],
        **fields: Any,
    ) -> DecisionRecord:
        record = self.log.append(
            t=self.belief.t,
            kind=kind,
            classification=classification,
            explanation=explain(facts),
            facts=facts,
            **fields,
        )
        self._result.decisions.append(record)
        return record

    # ================================================================== one second

    def step(self) -> StepResult:
        self._require_running()
        report = self.sim.step()
        self._result.report = report
        belief = self.belief
        belief.t = report.t
        belief.wind_deg, belief.wind_mps = report.wind
        belief.radio_edges = report.edges
        if report.smoke is not None:
            belief.known_plume = report.smoke
        trigger = self._public_events(report)
        self._contact(report)
        for message in report.messages:
            self.queue.enqueue(message)
        self._result.sent = self.queue.dispatch(report.t)
        for message in self._result.sent:
            self.intake.apply(message)
        self._caught_up(report)
        self._out_of_action()
        self._orders_done()
        self._silence()
        timed_out = self.escalations.tick(belief.t)
        if timed_out is not None:
            self._resolve(timed_out)
        if self.intake.new_rubble:
            self._replan_now |= self._rubble_in_the_way()
            self.intake.new_rubble.clear()
        self._extend_search()
        trigger = trigger or (self.intake.triggers.pop() if self.intake.triggers else None)
        self.intake.triggers.clear()
        self._plan(trigger)
        self._relay()
        self._shield()
        self.dispatch.renew_leases()
        self.dispatch.publish()
        self._show_ghosts()
        return self.take_result()

    def take_result(self) -> StepResult:
        """Everything recorded since the last call."""
        result, self._result = self._result, StepResult()
        return result

    def _public_events(self, report: TickReport) -> int | None:
        trigger = None
        for public in report.events:
            source = PUBLIC_SOURCES[public.type]
            trigger = self._emit(public.type, public.data, source, public.origin)
            self._settled = None
        return trigger

    def _contact(self, report: TickReport) -> None:
        """Notice who has gone silent and who is back. Dropouts of a few seconds are not news."""
        for aid, agent in self.belief.agents.items():
            connected = aid in report.connected
            update: dict[str, Any] = {"connected": connected}
            if connected:
                update["last_heard_t"] = report.t
                if not agent.connected:
                    silent = report.t - self._silent_since.pop(aid, report.t)
                    self._expected_silence.discard(aid)
                    if agent.status in ("unknown", "lost"):
                        update["status"] = "idle"
                    self.dispatch.catching_up.add(aid)
                    if aid in self._reported_silent and agent.status != "failed":
                        self._emit(
                            EventType.COMMS_RESTORED, {"agent_id": aid, "silent_s": silent}, aid, EventOrigin.SIMULATED
                        )
                    self._reported_silent.discard(aid)
            else:
                since = self._silent_since.setdefault(aid, report.t)
                if report.t - since == NOTICE_SILENCE_S and agent.status not in OFF_DUTY:
                    self._reported_silent.add(aid)
                    self._relay_due = report.t
                    if aid not in self._expected_silence:
                        self._emit(EventType.COMMS_LOSS, {"agent_id": aid}, "base", EventOrigin.SIMULATED)
            self.belief.agents[aid] = agent.model_copy(update=update)

    def _caught_up(self, report: TickReport) -> None:
        """An agent can be planned for again once its whole backlog has been read."""
        waiting = {m.sender for m in self.queue.waiting}
        for aid in list(self.dispatch.catching_up):
            if not self.belief.agents[aid].connected:
                self.dispatch.catching_up.discard(aid)
            elif aid not in waiting and aid not in self._silent_since:
                self.dispatch.catching_up.discard(aid)
                self._replan_now = True

    def _out_of_action(self) -> None:
        for aid, agent in self.belief.agents.items():
            if agent.status in OFF_DUTY and self.dispatch.release_all(aid):
                self._replan_now = True

    def _orders_done(self) -> None:
        for aid, name in list(self.dispatch.orders.items()):
            leg = self.dispatch.current_leg(aid)
            if self.dispatch.in_sync(aid) and (leg is None or leg.task_id != name):
                del self.dispatch.orders[aid]
                self._replan_now = True

    def _silence(self) -> None:
        """Run down the leases of silent agents, and give up on ones that should be home."""
        t = self.belief.t
        for aid, since in list(self._silent_since.items()):
            agent = self.belief.agents[aid]
            if agent.status in OFF_DUTY:
                continue
            silent = t - since
            for tid in self._released(aid, silent):
                task = self.belief.tasks[tid]
                facts = {
                    "template": "lease",
                    "agent": agent_name(aid),
                    "silent_s": round(silent, 1),
                    "task": task_name(task),
                }
                event = self._emit(
                    EventType.LEASE_EXPIRED, {"agent_id": aid, "task": task_name(task)}, "base", EventOrigin.SIMULATED
                )
                self._decide(
                    DecisionKind.LEASE_EXPIRE,
                    DecisionClassification.FACT,
                    facts,
                    trigger_event=event,
                    agents=[aid],
                    cells=[task.location],
                )
                self.belief.agents[aid] = agent = agent.model_copy(update={"status": "unknown"})
                self.intake.triggers.append(event)
            schedule = self.dispatch.schedules.get(aid)
            home_by = schedule.end_t if schedule is not None else since
            if t > max(home_by, since + 60.0 * SILENCE_RETURN_FACTOR) + 60.0:
                self.belief.agents[aid] = agent.model_copy(update={"status": "lost"})
                event = self._emit(
                    EventType.AGENT_LOST, {"agent_id": aid, "silent_s": silent}, "base", EventOrigin.SIMULATED
                )
                self.intake.triggers.append(event)

    def _released(self, aid: str, silent: float) -> list[str]:
        if self.silence_rule == "leases":
            return self.dispatch.expire_leases(aid)
        if self.silence_rule == "release" and silent >= NOTICE_SILENCE_S:
            return self.dispatch.release_queue(aid)
        return []

    def _rubble_in_the_way(self) -> bool:
        """Whether news about the ground affects an agent that drives."""
        rubble = self.intake.new_rubble
        return any(
            not is_air(agent.type) and rubble.intersection(self.dispatch.remaining_route(aid))
            for aid, agent in self.belief.agents.items()
        )

    def _extend_search(self) -> None:
        """When every block has been swept, go over the most promising ones again."""
        if any(t.type == TaskType.SEARCH and t.status not in FINISHED for t in self.belief.tasks.values()):
            return
        if not any(t.type == TaskType.SEARCH for t in self.belief.tasks.values()):
            return
        assert self.spec is not None
        named = [s for p in self.spec.phases for s in p.sectors]
        sectors = sorted(named or SECTOR_BOUNDS, key=lambda s: -expected_survivors(self.belief, s))
        self._search_round += 1
        fresh = generate_search_tasks(sectors, 2, self.belief.t, self._search_round)
        prior = self.belief.search_prior
        for task in fresh:
            if sum(float(prior[y, x]) for x, y in task.cells) >= WORTH_SEARCHING:
                self.belief.tasks[task.id] = task

    # ================================================================== planning

    def _builder(self) -> PlanBuilder:
        standing = {
            aid: schedule
            for aid, schedule in self.dispatch.schedules.items()
            if (aid == self.relay_id or not self.belief.agents[aid].connected)
            and self.belief.agents[aid].status not in OFF_DUTY
        }
        return PlanBuilder(self.belief, self.dispatch.starts(), self._pins, standing)

    def _idle_hands(self) -> bool:
        """Someone could be searching and is about to run out of work."""
        open_search = any(
            t.type != TaskType.RELAY
            and t.status == TaskStatus.PENDING
            and all(self.belief.tasks[d].status in FINISHED for d in t.depends_on)
            for t in self.belief.tasks.values()
        )
        return open_search and any(
            len(self.dispatch.queues[aid]) <= 1 and "aerial_search" in STANDARD_AGENT_TYPES[start.type].capabilities
            for aid, start in self.dispatch.starts().items()
        )

    def _plan(self, trigger: int | None) -> None:
        t = self.belief.t
        due = t - self._last_epoch_t >= FORESIGHT_EPOCH_S
        event = trigger is not None and t - self._last_epoch_t >= MIN_EPOCH_GAP_S
        if trigger is not None and not event:
            self.intake.triggers.append(trigger)  # Ask again once the gap has passed
        if due or event:
            self._replan_now = False
            self._foresight(trigger)
        elif self._replan_now or (t % MIN_EPOCH_GAP_S == 0 and self._idle_hands()):
            self._replan_now = False
            self._repair(trigger)

    def _repair(self, trigger: int | None) -> None:
        """Hand out open work without changing anything already agreed."""
        held = self.dispatch.sync_queues()
        builder = self._builder()
        plan = builder.repair(self._queues(builder), self.dispatch.modes, held)
        self._commit(plan, builder)
        self._log_assignments(plan, trigger, None)

    def _queues(self, builder: PlanBuilder) -> dict[str, list[str]]:
        return {aid: list(self.dispatch.queues[aid]) for aid in builder.starts}

    def _open_rescues(self) -> set[str]:
        """What a value judgement is about. An answer stands until a new rescue comes in."""
        return {
            t.id
            for t in self.belief.tasks.values()
            if t.priority_class == PriorityClass.P1 and t.status not in FINISHED
        }

    def _foresight(self, trigger: int | None) -> None:
        t = self.belief.t
        self._last_epoch_t = t
        self._epoch += 1
        held = self.dispatch.sync_queues()
        builder = self._builder()
        plans = builder.candidates(self._queues(builder), self.dispatch.modes, held)
        seed = self.seed * 100_003 + self._epoch
        forecast = run_foresight(self.belief, plans, self.policy, self._epoch, seed, self.n_rollouts, self.classifier)
        self.forecast = self._result.forecast = forecast
        if self.observer is not None:
            self.observer(self.belief, plans, forecast)
        by_id = {p.id: p for p in plans}
        repair = by_id.get("P-repair", plans[0])
        kind = forecast.classification
        answered = self._settled is not None and self._open_rescues() <= self._settled
        if kind == DecisionClassification.VALUE and not answered and self.escalations.may_open(t):
            self._ask(forecast, plans, trigger)
        if self.escalations.active is not None or kind == DecisionClassification.VALUE:
            # While a question is open, or was answered already, only hand out new work.
            self._commit(repair, builder)
            self._log_assignments(repair, trigger, forecast)
            return
        chosen = by_id[forecast.recommended]
        before = {tid: aid for aid, q in self.dispatch.queues.items() for tid in q}
        self._commit(chosen, builder)
        if chosen.id == CURRENT:
            return
        if chosen.id == "P-repair" and kind == DecisionClassification.FACT:
            self._log_assignments(chosen, trigger, forecast)
        else:
            self._log_switch(chosen, forecast, trigger, before)

    def _commit(self, plan: Plan, builder: PlanBuilder) -> None:
        routers = {
            aid: builder.view(plan.modes.get(aid, "standard")).router(start.type)
            for aid, start in builder.starts.items()
        }
        for tid in plan.shed:
            task = self.belief.tasks[tid]
            self.belief.tasks[tid] = task.model_copy(update={"shed": True})
        if plan.shed:
            self._decide(
                DecisionKind.SHED,
                DecisionClassification.FACT,
                {"template": "shed", "task": f"{len(plan.shed)} search blocks", "cause": "a rescue needs the agents"},
            )
        elif not any(
            t.priority_class == PriorityClass.P1 and t.status not in FINISHED for t in self.belief.tasks.values()
        ):
            for tid, task in self.belief.tasks.items():
                if task.shed:
                    self.belief.tasks[tid] = task.model_copy(update={"shed": False})
        self.dispatch.adopt(plan, routers)

    # ------------------------------------------------------------------ what gets logged

    def _log_assignments(self, plan: Plan, trigger: int | None, forecast: Forecast | None) -> None:
        for bid in plan.bids:
            task = self.belief.tasks[bid.task_id]
            facts: dict[str, Any] = {
                "template": "assign",
                "agent": agent_name(bid.agent_id),
                "task": task_name(task),
                "eta_s": round(bid.done_t - self.belief.t, 1),
            }
            if bid.runner_up is not None and bid.runner_up_gain is not None:
                facts["runner_up"] = agent_name(bid.runner_up)
                facts["margin"] = round(max(0.0, bid.gain - bid.runner_up_gain), 4)
            self._decide(
                DecisionKind.ASSIGN,
                DecisionClassification.FACT,
                facts,
                trigger_event=trigger,
                forecast_epoch=forecast.epoch if forecast else None,
                chosen=bid.agent_id,
                options=[a for a in (bid.agent_id, bid.runner_up) if a],
                agents=[bid.agent_id],
                cells=[task.location],
            )

    @staticmethod
    def _outcome_facts(forecast: Forecast, plan_id: str, prefix: str) -> dict[str, float]:
        c = next(c for c in forecast.candidates if c.plan_id == plan_id)
        return {f"{prefix}_aid": c.esa_mean, f"{prefix}_loss": c.p_agent_loss, f"{prefix}_p1": c.p_p1_fail}

    def _log_switch(self, plan: Plan, forecast: Forecast, trigger: int | None, before: dict[str, str]) -> None:
        moved = sorted({aid for aid, q in plan.queues.items() if any(before.get(tid) != aid for tid in q)})
        fields: dict[str, Any] = {
            "trigger_event": trigger,
            "forecast_epoch": forecast.epoch,
            "chosen": plan.id,
            "options": [c.plan_id for c in forecast.candidates],
            "agents": moved,
        }
        if forecast.classification == DecisionClassification.POLICY:
            rate = self.policy.exchange_rate_agent_loss_vs_esa
            other = next(p for p in forecast.front if p != plan.id)
            facts: dict[str, Any] = {
                "template": "switch_policy",
                "plan": plan_name(plan.id),
                "other": plan_name(other),
                "rate": rate,
            }
            facts |= self._outcome_facts(forecast, plan.id, "chosen") | self._outcome_facts(forecast, other, "other")
            self._decide(DecisionKind.SWITCH_PLAN, DecisionClassification.POLICY, facts, **fields)
            return
        delta = next(d for d in forecast.paired_deltas if d.a == plan.id)
        old, new = (self._outcome_facts(forecast, pid, "x") for pid in (CURRENT, plan.id))
        gains = []
        if delta.d_esa_ci95[0] > 0:
            gains.append("expected aid")
        if delta.d_ploss_ci95[1] < 0:
            gains.append("agent-loss risk")
        if delta.d_p1fail_ci95[1] < 0:
            gains.append("rescue-failure risk")
        facts = {
            "template": "switch",
            "plan": plan_name(plan.id),
            "better_on": " and ".join(gains),
            "d_aid": delta.d_esa_mean,
            "d_aid_low": delta.d_esa_ci95[0],
            "d_aid_high": delta.d_esa_ci95[1],
            "loss_before": old["x_loss"],
            "loss_after": new["x_loss"],
            "p1_before": old["x_p1"],
            "p1_after": new["x_p1"],
        }
        self._decide(DecisionKind.SWITCH_PLAN, DecisionClassification.FACT, facts, **fields)

    # ------------------------------------------------------------------ escalation

    def _ask(self, forecast: Forecast, plans: list[Plan], trigger: int | None) -> None:
        front = [c for c in forecast.candidates if c.plan_id in forecast.front]
        rescues = self._open_rescues()
        target = next((t.location for t in self.belief.tasks.values() if t.id in rescues), None)
        if forecast.mission_at_risk:
            facts: dict[str, Any] = {
                "template": "escalate_risk",
                "best_p1": min(c.p_p1_fail for c in forecast.candidates),
                "floor": self.policy.p1_fail_floor,
            }
        else:
            a = max(front, key=lambda c: c.esa_mean)
            b = min(front, key=lambda c: c.p_agent_loss)
            facts = {"template": "escalate", "plan_a": plan_name(a.plan_id), "plan_b": plan_name(b.plan_id)}
            facts |= self._outcome_facts(forecast, a.plan_id, "a") | self._outcome_facts(forecast, b.plan_id, "b")
        record = self._decide(
            DecisionKind.ESCALATE,
            DecisionClassification.VALUE,
            facts,
            trigger_event=trigger,
            forecast_epoch=forecast.epoch,
            options=forecast.front,
            cells=[target] if target else [],
        )
        names = {p.id: plan_name(p.id).removeprefix("the ") for p in plans}
        titles = {pid: name[:1].upper() + name[1:] for pid, name in names.items()}
        self.escalations.open(self.belief.t, forecast, record.explanation, titles, self.policy.p1_fail_floor, target)
        self._asked = (forecast, rescues)
        self._result.escalation_changed = True

    def _resolve(self, resolution: Resolution) -> None:
        """Carry out the chosen plan, rebuilt for the situation as it is now."""
        assert self._asked is not None
        forecast, self._settled = self._asked
        self._asked = None
        self._result.escalation_changed = True
        held = self.dispatch.sync_queues()
        builder = self._builder()
        plan = builder.recipe(resolution.option, self._queues(builder), self.dispatch.modes, held)
        self._commit(plan, builder)
        facts: dict[str, Any] = {"plan": plan_name(resolution.option), "response_s": resolution.response_s}
        facts |= self._outcome_facts(forecast, resolution.option, "chosen")
        if resolution.timed_out:
            facts["template"] = "switch_timeout"
        else:
            facts["template"] = "switch_operator"
            front = [c for c in forecast.candidates if c.plan_id in forecast.front]
            facts["default"] = plan_name(default_option(front, self.policy.p1_fail_floor))
        self._decide(
            DecisionKind.SWITCH_PLAN,
            DecisionClassification.VALUE,
            facts,
            forecast_epoch=forecast.epoch,
            chosen=resolution.option,
            options=forecast.front,
            operator_choice=OperatorChoice(
                option="DEFAULT_ON_TIMEOUT" if resolution.timed_out else resolution.option,
                t=self.belief.t,
                operator="none" if resolution.timed_out else "op-1",
                response_s=resolution.response_s,
            ),
        )

    # ------------------------------------------------------------------ relay

    def _relay(self) -> None:
        """Keep the relay where it connects the most agents over the next five minutes."""
        t = self.belief.t
        relay_id = self.relay_id
        if relay_id is None:
            return
        relay = self.belief.agents[relay_id]
        wanted = self.spec is not None and any(c.type == "comms" for c in self.spec.constraints)
        if not wanted or t < self._relay_due or relay.status in OFF_DUTY:
            return
        if not relay.connected or relay_id in self.dispatch.orders:
            return
        self._relay_due = t + RELAY_REPLAN_S
        view = MapView(self.belief, "standard")
        others = {aid: a for aid, a in self.belief.agents.items() if aid != relay_id and a.status not in OFF_DUTY}
        moments = np.arange(0.0, RELAY_WINDOW_S + 1.0, 30.0)
        positions = {aid: np.array([self.dispatch.predicted(aid, t + m) for m in moments]) for aid in others}
        found = place_relay(
            positions,
            {aid: a.type for aid, a in others.items()},
            relay.pos,
            view.router(relay.type).passable,
            relay.type,
        )
        start = AgentStart(relay_id, relay.type, relay.pos, relay.battery, 0, t)
        low = relay.battery < 0.6 and max(abs(relay.pos[0] - 2), abs(relay.pos[1] - 2)) <= 1
        reserve = reserve_at(relay.type, relay.pos, 0, self.belief.wind_deg, self.belief.wind_mps)
        if found is None or low or relay.battery < reserve + 0.05:
            return
        post, coverage = found
        schedule = relay_schedule(start, post, view)
        if schedule is None:
            return
        self.dispatch.send(relay_id, schedule, view.router(relay.type))
        if post != self._relay_post:
            self._relay_post = post
            self._decide(
                DecisionKind.RELAY_MOVE,
                DecisionClassification.FACT,
                {
                    "template": "relay",
                    "agent": agent_name(relay_id),
                    "cell": f"{post[0]}, {post[1]}",
                    "coverage": round(coverage, 4),
                    "window_s": RELAY_WINDOW_S,
                },
                agents=[relay_id],
                cells=[post],
            )

    # ------------------------------------------------------------------ shield

    def _violations(self) -> list[Violation]:
        routes = {aid: self.dispatch.remaining_route(aid) for aid in self.belief.agents}
        homing = {aid for aid in self.belief.agents if self.dispatch.is_homing(aid)}
        return SafetyShield(self.belief).check_all(routes, homing, self.dispatch.rank())

    def _shield(self) -> None:
        """The last word on every committed route, every second."""
        t = self.belief.t
        found = self._violations()
        if not found and not any(c.hold for c in self.dispatch.commitments.values()):
            return
        fresh = [v for v in found if t - self._episodes.get((v.agent_id, v.invariant), -math.inf) > SHIELD_QUIET_S]
        for v in fresh:
            self._ghost(v.agent_id)
        if fresh or t % PLUME_UPDATE_S == 0:
            # Give the planner one chance to route around the problem, or to release a held agent.
            self._repair(None)
            if self.relay_id is not None and (
                any(v.agent_id == self.relay_id for v in found) or self.dispatch.commitments[self.relay_id].hold
            ):
                self._relay_due = t
                self._relay()
        still = {v.agent_id: v for v in self._violations()}
        for v in found:
            self._episodes[v.agent_id, v.invariant] = t
        for v in fresh:
            self._log_shield(v)
            if v.agent_id not in still:
                self._log_reroute(v)
        for aid, v in still.items():
            self._override(aid, v)

    def _override(self, aid: str, v: Violation) -> None:
        commitment = self.dispatch.commitments[aid]
        router = commitment.router
        if router is None:
            return
        if v.action == "retreat" and v.retreat_to is not None:
            leg = self.dispatch.current_leg(aid)
            if leg is None or leg.task_id != "retreat":
                self.dispatch.go_to(aid, "retreat", straight_cells(v.cell, v.retreat_to), router, stay_s=60.0)
        elif v.action == "return":
            path = router.path(self.belief.agents[aid].pos, (2, 2))
            if path and not self.dispatch.is_homing(aid):
                self.dispatch.release_all(aid)
                self.dispatch.go_to(aid, "return", path, router)
        elif not commitment.hold:
            self.dispatch.hold(aid)

    def _log_shield(self, v: Violation, refused_order: bool = False, where: str = "") -> None:
        facts: dict[str, Any] = {
            "template": "shield",
            "agent": agent_name(v.agent_id),
            "invariant": v.invariant,
            "action": "reject" if refused_order else v.action,
            "lead_s": v.lead_s,
        }
        for key in ("hazard", "battery", "reserve"):
            if getattr(v, key) is not None:
                facts[key] = getattr(v, key)
        if v.other:
            facts["other"] = agent_name(v.other)
        if where:
            facts["task"] = where
        self._decide(
            DecisionKind.SHIELD_OVERRIDE,
            DecisionClassification.SAFETY,
            facts,
            chosen=v.action,
            agents=[v.agent_id],
            cells=[v.cell],
        )

    def _log_reroute(self, v: Violation) -> None:
        queue = self.dispatch.queues.get(v.agent_id, [])
        causes = {"I1": "smoke is moving over the old one", "I3": "the old one enters a closed zone"}
        facts = {
            "template": "reroute",
            "agent": agent_name(v.agent_id),
            "task": task_name(self.belief.tasks[queue[0]]) if queue else "its post",
            "cause": causes.get(v.invariant, "the old one is blocked"),
        }
        self._decide(DecisionKind.REROUTE, DecisionClassification.FACT, facts, agents=[v.agent_id], cells=[v.cell])

    def _ghost(self, aid: str) -> None:
        agent = self.belief.agents[aid]
        self.belief.agents[aid] = agent.model_copy(update={"ghost_route": self.dispatch.remaining_route(aid)})
        self._ghosts[aid] = self.belief.t + GHOST_ROUTE_S

    def _show_ghosts(self) -> None:
        for aid, until in list(self._ghosts.items()):
            if self.belief.t >= until:
                del self._ghosts[aid]
                self.belief.agents[aid] = self.belief.agents[aid].model_copy(update={"ghost_route": []})
