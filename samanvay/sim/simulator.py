"""The simulated world (Spec 6.1): physics, sensors, radio and the agents' onboard logic.

The simulator owns the ground truth. The rest of the system talks to it only through
``send_plan``, ``inject`` and the messages that ``step`` hands back, the way a control
room would talk to real agents over a radio.

Agents follow the last plan they received. When the link is down they keep going, buffer
what they see, and look after themselves: they stop short of dense smoke, drive around
rubble, and go home when the battery reaches the reserve or the silence lasts too long.

Every random draw is fixed by the seed and by what is being drawn (which cell, which look,
which agent), never by the order of events. Two missions on one seed therefore face the
same luck, which is what makes paired comparisons between policies meaningful.
"""

import math
from dataclasses import dataclass
from typing import Any

import numpy as np

from samanvay.core.belief import BeliefState, FloatGrid, build_search_prior
from samanvay.core.constants import (
    BASE_COORDINATES,
    BASE_PAD_RADIUS_CELLS,
    CELL_METERS,
    CHARGE_PER_S,
    CONFIRM_THRESHOLD,
    DISMISS_THRESHOLD,
    GRID_HEIGHT,
    GRID_WIDTH,
    PLUME_EMISSION,
    PLUME_NO_FLY_THRESHOLD,
    PLUME_UPDATE_S,
    RELOAD_S,
    RESCAN_INTERVAL_S,
    SIM_DT_S,
    SMOKE_RISK_ONSET,
    SMOKE_SIGHT_CELLS,
    URGENCY_PRIOR,
    VERIFY_LOOK_S,
    VERIFY_MAX_S,
    WIND_WALK_DEG_PER_SQRT_MIN,
)
from samanvay.core.energy import drain_rate, ground_speed, reserve_at
from samanvay.core.grid import Cell, Router, in_grid
from samanvay.core.messages import AgentMessage, MessageType, PlanUpload, PublicEvent, merge_telemetry
from samanvay.core.models import AgentState, EventOrigin, EventType, Leg, Payload, ScenarioManifest
from samanvay.core.plume import advance_plume, smoke_loss_rate
from samanvay.core.radio import compute_radio_mesh
from samanvay.core.registry import STANDARD_AGENT_TYPES, is_air, sensor_for
from samanvay.core.setup import MissionSetup, Stress
from samanvay.core.truth import AgentTruth, SurvivorTruth, TruthWorld
from samanvay.core.zones import PRACTICE
from samanvay.sim.scenario_generator import aftershock_cells, generate_scenario

_LOOK_DRAWS = 32


@dataclass(frozen=True)
class TickReport:
    """Everything that reaches the base in one second, before the base-link budget."""

    t: float
    messages: list[AgentMessage]
    connected: set[str]
    edges: list[tuple[str, str]]
    events: list[PublicEvent]
    wind: tuple[float, float]
    smoke: FloatGrid | None  # Present when the smoke map was refreshed this tick


@dataclass(frozen=True)
class SurvivorOutcome:
    """Ground truth about one survivor, released only when the mission is over."""

    id: str
    cell: Cell
    urgency: str
    t_detected: float | None
    t_aided: float | None
    aided_by: str | None


def _near_base(agent: AgentTruth) -> bool:
    dx, dy = agent.pos[0] - BASE_COORDINATES[0], agent.pos[1] - BASE_COORDINATES[1]
    return max(abs(dx), abs(dy)) <= BASE_PAD_RADIUS_CELLS


class Simulator:
    """Ground truth and physics, advanced in fixed one-second ticks."""

    def __init__(self, manifest: ScenarioManifest, truth: TruthWorld, stress: Stress | None = None) -> None:
        self._manifest = manifest
        self._stress = stress or Stress()
        self._truth = truth
        self._t = 0.0
        self._ended = False
        streams = [np.random.default_rng(s) for s in np.random.SeedSequence([truth.seed, 7]).spawn(3)]
        look_rng, loss_rng, wind_rng = streams
        self._look_draws = look_rng.random((GRID_HEIGHT, GRID_WIDTH, _LOOK_DRAWS))
        self._look_count = np.zeros((GRID_HEIGHT, GRID_WIDTH), dtype=np.int64)
        # An agent is lost when its accumulated smoke exposure passes this draw.
        self._loss_threshold = {aid: float(loss_rng.exponential()) for aid in truth.agents}
        self._exposure = dict.fromkeys(truth.agents, 0.0)
        self._wind_steps = wind_rng.normal(0.0, 1.0, size=4096)
        self._last_look: dict[str, dict[Cell, float]] = {aid: {} for aid in truth.agents}
        self._reported: dict[str, dict[Cell, str]] = {aid: {} for aid in truth.agents}
        self._outbox: dict[str, list[AgentMessage]] = {aid: [] for aid in truth.agents}
        self._message_count = 0
        self._schedule = sorted(
            [(e.t, EventOrigin.SCHEDULED, e) for e in manifest.scheduled_events]
            + [(e.t, EventOrigin.SIMULATED, e) for e in truth.stochastic_events],
            key=lambda item: item[0],
        )
        self._pending_public: list[PublicEvent] = []

    @classmethod
    def create(
        cls, family: str = "F1", seed: int = 42, zone: str = PRACTICE, setup: MissionSetup | None = None
    ) -> "Simulator":
        setup = setup or MissionSetup()
        return cls(*generate_scenario(family, seed, zone=zone, setup=setup), setup.stress)

    # ------------------------------------------------------------------ public facts

    @property
    def t(self) -> float:
        return self._t

    @property
    def scenario_id(self) -> str:
        return self._manifest.scenario_id

    @property
    def agent_ids(self) -> list[str]:
        return list(self._truth.agents)

    def initial_belief(self) -> BeliefState:
        """What a control room knows at the start: the old map, a public shake map, a fire report."""
        quake = self._manifest.quake
        belief = BeliefState(
            observed_terrain=[row[:] for row in self._truth.base_terrain],
            search_prior=build_search_prior(
                self._truth.base_terrain, quake.epicentre_cell, quake.intensity_decay_cells
            ),
            plume_source=self._truth.plume_source,
            plume_strength=self._truth.plume_strength,
            wind_deg=self._truth.wind_deg,
            wind_mps=self._truth.wind_mps,
        )
        for aid, agent in self._truth.agents.items():
            spec = STANDARD_AGENT_TYPES[agent.type_id]
            belief.agents[aid] = AgentState(
                id=aid,
                type=agent.type_id,
                pos=agent.cell,
                alt_band=agent.alt_band,
                battery=agent.battery,
                drain_rate_est=drain_rate(agent.type_id, agent.kits),
                reserve_required=reserve_at(agent.type_id, agent.pos),
                payload=Payload(capacity=spec.payload_capacity, carrying=["medkit"] * agent.kits),
            )
        return belief

    # ------------------------------------------------------------------ control

    def send_plan(self, agent_id: str, plan: PlanUpload) -> bool:
        """Upload a plan. Fails when the agent is out of contact."""
        agent = self._truth.agents[agent_id]
        if not agent.connected or agent.lost or not agent.active:
            return False
        old = agent.plan.legs[agent.leg_index] if self._current_leg(agent) and agent.plan else None
        same_work = (
            old is not None
            and agent.dwelling
            and bool(plan.legs)
            and plan.legs[0].task_id == old.task_id
            and plan.legs[0].kind == old.kind
        )
        if plan.legs and plan.legs[0].waypoints:
            first_leg = plan.legs[0]
            if math.dist(agent.pos, first_leg.waypoints[0]) > 3.0 and not same_work:
                # The plan starts somewhere else. Use the map to get to it, never a blind straight line.
                way = plan.router.path(agent.cell, first_leg.waypoints[0])
                joined = first_leg.model_copy(update={"waypoints": [*way, *first_leg.waypoints[1:]]})
                plan = PlanUpload(plan.version, (joined, *plan.legs[1:]), plan.router, plan.silence_limit_s, plan.hold)
        agent.plan = plan
        agent.leg_index = 0
        agent.waypoint_index = len(plan.legs[0].waypoints) if same_work else 0
        agent.going_home = False
        agent.holding = plan.hold
        if not same_work:
            agent.dwelling = False
            if plan.legs:
                # The plan was made from the last reported position; do not fly back to it.
                first = plan.legs[0].waypoints[:3]
                gaps = [math.dist(agent.pos, cell) for cell in first]
                agent.waypoint_index = gaps.index(min(gaps)) if gaps else 0
        return True

    def inject(self, event_type: EventType, params: dict[str, Any], origin: EventOrigin) -> None:
        """Make something happen. The effect is physical; the public part is announced next tick."""
        self._apply(event_type, params, origin)

    def debrief(self) -> list[SurvivorOutcome]:
        """End the mission and release the truth about the survivors."""
        self._ended = True
        return [
            SurvivorOutcome(s.id, s.cell, s.urgency, s.t_discovered, s.t_aided, s.aided_by)
            for s in self._truth.survivors.values()
        ]

    # ------------------------------------------------------------------ one second

    def step(self) -> TickReport:
        if self._ended:
            raise RuntimeError("The mission has ended")
        self._t += SIM_DT_S
        self._truth.t = self._t
        while self._schedule and self._schedule[0][0] <= self._t:
            _, origin, event = self._schedule.pop(0)
            params = dict(event.params)
            if event.cells:
                params["cells"] = [tuple(c) for c in event.cells]
            self._apply(event.type, params, origin)

        smoke = None
        if self._t % PLUME_UPDATE_S == 0:
            smoke = self._advance_smoke()

        for agent in self._truth.agents.values():
            if not agent.lost:
                self._act(agent)

        connected, edges = self._radio()
        messages: list[AgentMessage] = []
        for aid in self._truth.agents:
            if aid in connected:
                messages += self._outbox[aid]
                self._outbox[aid] = []
        events, self._pending_public = self._pending_public, []
        return TickReport(
            t=self._t,
            messages=messages,
            connected=connected,
            edges=edges,
            events=events,
            wind=(self._truth.wind_deg, self._truth.wind_mps),
            smoke=smoke,
        )

    # ------------------------------------------------------------------ world

    def _apply(self, event_type: EventType, params: dict[str, Any], origin: EventOrigin) -> None:
        agent = self._truth.agents.get(str(params.get("agent_id", "")))
        public: dict[str, Any] | None = None
        if event_type == EventType.AFTERSHOCK:
            cells = params.get("cells") or aftershock_cells(
                self._truth.realized_terrain,
                params["cell"],
                np.random.default_rng([self._truth.seed, *params["cell"]]),
            )
            for x, y in cells:
                if self._truth.realized_terrain[y][x] in ("building", "road", "open"):
                    self._truth.realized_terrain[y][x] = "rubble"
            # The tremor is felt by everyone. What it broke has to be seen by an agent.
            public = {"cell": tuple(params.get("cell") or cells[0])}
        elif event_type == EventType.FLOOD_RISE:
            for x, y in params["cells"]:
                if self._truth.realized_terrain[y][x] in ("road", "open"):
                    self._truth.realized_terrain[y][x] = "water"
            public = {}  # The gauge says that the water rose. Where it went has to be seen.
        elif event_type == EventType.WEATHER_CHANGE:
            self._truth.wind_deg = float(params.get("wind_deg", self._truth.wind_deg)) % 360.0
            self._truth.wind_mps = float(params.get("wind_mps", self._truth.wind_mps))
            public = {"wind_deg": self._truth.wind_deg, "wind_mps": self._truth.wind_mps}
        elif event_type == EventType.DETECTION:
            pass  # A report from the operator changes what is believed, not what is there.
        elif agent is None or agent.lost:
            return
        elif event_type == EventType.COMMS_LOSS:
            until = self._t + float(params.get("duration_s", 60.0))
            agent.comms_denied_until = max(agent.comms_denied_until, until)
        elif event_type == EventType.BATTERY_FAULT:
            agent.battery = max(0.0, agent.battery - 0.25)
            self._send(agent, "BATTERY_ANOMALY", {"battery": round(agent.battery, 4), "drop": 0.25})
        elif event_type == EventType.AGENT_FAILURE and agent.active:
            agent.active = False
            self._send(agent, "AGENT_FAULT", {"cell": agent.cell})
        if public is not None:
            self._pending_public.append(PublicEvent(event_type, origin, public))

    @property
    def _wind_mps(self) -> float:
        """The wind that acts. Under stress it differs from the wind that is reported."""
        return self._truth.wind_mps * self._stress.wind

    def _advance_smoke(self) -> FloatGrid:
        truth = self._truth
        step = float(self._wind_steps[int(self._t / PLUME_UPDATE_S) % self._wind_steps.size])
        truth.wind_deg = (truth.wind_deg + WIND_WALK_DEG_PER_SQRT_MIN * math.sqrt(PLUME_UPDATE_S / 60.0) * step) % 360.0
        truth.plume_grid = advance_plume(
            truth.plume_grid,
            truth.plume_source,
            truth.wind_deg,
            self._wind_mps,
            truth.plume_strength * PLUME_EMISSION,
        )
        return truth.plume_grid.copy()

    def _radio(self) -> tuple[set[str], list[tuple[str, str]]]:
        """Links between radios that are on. A denied radio cannot relay for others either."""
        live = {
            aid: a
            for aid, a in self._truth.agents.items()
            if not a.lost and a.battery > 0.0 and self._t >= a.comms_denied_until
        }
        connected, edges = compute_radio_mesh(
            {aid: a.pos for aid, a in live.items()},
            {aid: STANDARD_AGENT_TYPES[a.type_id].radio_range_m for aid, a in live.items()},
        )
        for aid, agent in self._truth.agents.items():
            agent.connected = aid in connected
            if agent.connected:
                agent.silent_since = None
            elif agent.silent_since is None:
                agent.silent_since = self._t
        return connected, edges

    def _send(self, agent: AgentTruth, kind: MessageType, data: dict[str, Any]) -> None:
        self._message_count += 1
        message = AgentMessage(f"m{self._message_count}", agent.id, kind, self._t, data)
        box = self._outbox[agent.id]
        if kind == "TELEMETRY":
            for i, old in enumerate(box):
                if old.type == "TELEMETRY":
                    box[i] = merge_telemetry(old, message)
                    return
        box.append(message)

    # ------------------------------------------------------------------ onboard logic

    @staticmethod
    def _current_leg(agent: AgentTruth) -> Leg | None:
        if agent.plan is None or agent.leg_index >= len(agent.plan.legs):
            return None
        return agent.plan.legs[agent.leg_index]

    def _next_leg(self, agent: AgentTruth) -> None:
        agent.leg_index += 1
        agent.waypoint_index = 0
        agent.dwelling = False

    def _go_home(self, agent: AgentTruth) -> None:
        """Drop the plan and take the known way back."""
        assert agent.plan is not None
        router = agent.plan.router
        path = router.path(agent.cell, BASE_COORDINATES) or [agent.cell]
        home = Leg(task_id="rtb", kind="RTB", waypoints=path, dwell_s=RELOAD_S)
        agent.plan = PlanUpload(agent.plan.version, (home,), router, math.inf)
        agent.leg_index = agent.waypoint_index = 0
        agent.dwelling = agent.holding = False
        agent.going_home = True

    def _act(self, agent: AgentTruth) -> None:
        air = is_air(agent.type_id)
        if not agent.active:
            self._report(agent, "failed", [], [])
            return

        parked = _near_base(agent)
        if not agent.going_home and not parked and agent.plan is not None:
            wind = (self._truth.wind_deg, self._truth.wind_mps)
            reserve = reserve_at(agent.type_id, agent.pos, agent.kits, *wind)
            silent = self._t - agent.silent_since if agent.silent_since is not None else 0.0
            if agent.battery <= reserve or silent > agent.plan.silence_limit_s:
                self._go_home(agent)

        moved, headwind = 0.0, 0.0
        leg = self._current_leg(agent)
        smoke = float(self._truth.plume_grid[agent.cell[1], agent.cell[0]])
        if air and not parked and smoke >= PLUME_NO_FLY_THRESHOLD:
            moved = self._flee_smoke(agent)
        elif leg is not None and not agent.holding:
            if agent.waypoint_index < len(leg.waypoints):
                moved, headwind = self._move(agent, leg, air)
            leg = self._current_leg(agent)
            if leg is not None and agent.waypoint_index >= len(leg.waypoints):
                self._work(agent, leg)

        parked = _near_base(agent)
        if parked:
            agent.battery = min(1.0, agent.battery + CHARGE_PER_S)
            agent.base_time += SIM_DT_S
            if agent.base_time >= RELOAD_S:
                agent.kits = STANDARD_AGENT_TYPES[agent.type_id].payload_capacity
        else:
            agent.base_time = 0.0
            rate = drain_rate(agent.type_id, agent.kits, headwind, moving=moved > 0.0) * self._stress.drain
            agent.battery = max(0.0, agent.battery - rate * SIM_DT_S)
            if air:
                hazard = float(self._truth.plume_grid[agent.cell[1], agent.cell[0]])
                self._exposure[agent.id] += float(smoke_loss_rate(hazard)) * SIM_DT_S
            if agent.battery <= 0.0 or self._exposure[agent.id] >= self._loss_threshold[agent.id]:
                agent.lost = True  # Nothing more is ever heard from it.
                self._outbox[agent.id].clear()
                return

        low_pass = leg.low_pass if leg is not None else False
        looks = [] if parked else self._look_around(agent, low_pass)
        terrain = self._see_terrain(agent)
        self._report(agent, self._status(agent, parked, moved), looks, terrain)

    def _status(self, agent: AgentTruth, parked: bool, moved: float) -> str:
        leg = self._current_leg(agent)
        if parked and moved == 0.0:
            return "charging" if agent.battery < 0.999 else "idle"
        if agent.going_home or (leg is not None and leg.kind == "RTB"):
            return "rtb"
        if agent.holding or (leg is not None and moved == 0.0 and not agent.dwelling):
            return "holding"
        return "executing" if leg is not None else "idle"

    def _report(self, agent: AgentTruth, status: str, looks: list[Any], terrain: list[Any]) -> None:
        leg = self._current_leg(agent)
        self._send(
            agent,
            "TELEMETRY",
            {
                "pos": agent.cell,
                "alt_band": agent.alt_band,
                "battery": round(agent.battery, 5),
                "kits": agent.kits,
                "status": status,
                "plan_version": agent.plan.version if agent.plan else 0,
                "going_home": agent.going_home,
                "leg_index": agent.leg_index,
                "waypoint_index": agent.waypoint_index,
                "dwelling": agent.dwelling,
                "route": list(leg.waypoints[agent.waypoint_index :]) if leg is not None else [],
                "looks": looks,
                "terrain": terrain,
            },
        )

    def _move(self, agent: AgentTruth, leg: Leg, air: bool) -> tuple[float, float]:
        """Follow the leg for one second. Returns cells moved and the headwind met."""
        time_left = SIM_DT_S
        moved = headwind = 0.0
        traversable = STANDARD_AGENT_TYPES[agent.type_id].traversable
        while time_left > 1e-9 and agent.waypoint_index < len(leg.waypoints):
            target = leg.waypoints[agent.waypoint_index]
            if not air and self._truth.realized_terrain[target[1]][target[0]] not in traversable:
                self._blocked(agent, leg, target)
                break
            if air and target != agent.cell:
                ahead = float(self._truth.plume_grid[target[1], target[0]])
                here = float(self._truth.plume_grid[agent.cell[1], agent.cell[0]])
                # Out of contact, nobody has weighed the risk, so it takes none.
                limit = PLUME_NO_FLY_THRESHOLD if agent.connected else SMOKE_RISK_ONSET
                if ahead >= limit and ahead >= here:
                    if not self._around_smoke(agent, leg, limit):
                        break  # Wait here; the base or the wind will open a way.
                    leg = self._current_leg(agent) or leg
                    continue
            dx, dy = target[0] - agent.pos[0], target[1] - agent.pos[1]
            distance = math.hypot(dx, dy)
            speed, headwind = ground_speed(agent.type_id, dx, dy, self._truth.wind_deg, self._wind_mps)
            reach = speed * time_left / CELL_METERS
            if distance <= reach:
                agent.pos = (float(target[0]), float(target[1]))
                agent.waypoint_index += 1
                time_left -= distance * CELL_METERS / speed
                moved += distance
            else:
                share = reach / distance
                agent.pos = (agent.pos[0] + dx * share, agent.pos[1] + dy * share)
                moved += reach
                time_left = 0.0
        return moved, headwind

    def _around_smoke(self, agent: AgentTruth, leg: Leg, limit: float) -> bool:
        """Detour using the smoke its own camera can see. Returns whether there is one."""
        if agent.connected or self._t < agent.next_detour_t:
            return False  # In contact, the base plans the detour.
        assert agent.plan is not None
        agent.next_detour_t = self._t + PLUME_UPDATE_S
        ys, xs = np.nonzero(self._truth.plume_grid >= limit)
        near = np.hypot(xs - agent.pos[0], ys - agent.pos[1]) <= SMOKE_SIGHT_CELLS
        passable = agent.plan.router.passable.copy()
        passable[ys[near], xs[near]] = False
        rest = [c for c in leg.waypoints[agent.waypoint_index :] if passable[c[1], c[0]]]
        router = Router(passable)
        way = router.path(agent.cell, rest[0]) if rest else []
        if len(way) < 2:
            return False
        legs = list(agent.plan.legs)
        legs[agent.leg_index] = leg.model_copy(update={"waypoints": way[1:] + rest[1:]})
        agent.plan = PlanUpload(agent.plan.version, tuple(legs), agent.plan.router, agent.plan.silence_limit_s)
        agent.waypoint_index = 0
        return True

    def _flee_smoke(self, agent: AgentTruth) -> float:
        """Dense smoke has closed over the drone: leave by the shortest way out."""
        ys, xs = np.nonzero(self._truth.plume_grid < SMOKE_RISK_ONSET)
        nearest = int(np.argmin(np.hypot(xs - agent.pos[0], ys - agent.pos[1])))
        dx, dy = xs[nearest] - agent.pos[0], ys[nearest] - agent.pos[1]
        speed, _ = ground_speed(agent.type_id, dx, dy, self._truth.wind_deg, self._wind_mps)
        share = min(1.0, speed * SIM_DT_S / CELL_METERS / math.hypot(dx, dy))
        agent.pos = (agent.pos[0] + dx * share, agent.pos[1] + dy * share)
        agent.dwelling = False
        return share * math.hypot(dx, dy)

    def _blocked(self, agent: AgentTruth, leg: Leg, cell: Cell) -> None:
        """A ground agent met rubble or water: tell the base and look for another way with what it knows."""
        assert agent.plan is not None
        traversable = STANDARD_AGENT_TYPES[agent.type_id].traversable
        seen = [c for c, known in self._reported[agent.id].items() if known not in traversable]
        kind = self._truth.realized_terrain[cell[1]][cell[0]]
        self._reported[agent.id][cell] = kind
        passable = agent.plan.router.passable.copy()
        for x, y in [*seen, cell]:
            passable[y, x] = False
        router = Router(passable)
        goal = leg.waypoints[-1]
        detour = router.path(agent.cell, goal)
        self._send(agent, "BLOCKAGE", {"cell": cell, "kind": kind, "task_id": leg.task_id, "detour": bool(detour)})
        legs = list(agent.plan.legs)
        if detour:
            legs[agent.leg_index] = leg.model_copy(update={"waypoints": detour})
            agent.plan = PlanUpload(agent.plan.version, tuple(legs), router, agent.plan.silence_limit_s)
            agent.waypoint_index = 0
        else:
            agent.plan = PlanUpload(agent.plan.version, tuple(legs), router, agent.plan.silence_limit_s)
            agent.holding = True

    def _work(self, agent: AgentTruth, leg: Leg) -> None:
        """Do what the leg asks for at its end point."""
        if not agent.dwelling:
            agent.dwelling = True
            agent.dwell_left = VERIFY_MAX_S if leg.kind == "VERIFY" else leg.dwell_s
            agent.verify_posterior = leg.prior
            agent.verify_urgency = None
        if leg.kind == "VERIFY":
            self._verify(agent, leg)
            return
        agent.dwell_left -= SIM_DT_S
        if agent.dwell_left > 0.0:
            return
        if leg.kind == "DELIVER":
            self._deliver(agent, leg)
        elif leg.kind == "SEARCH":
            self._send(agent, "TASK_DONE", {"task_id": leg.task_id, "outcome": "searched"})
        elif leg.kind == "GOTO":
            self._send(agent, "TASK_DONE", {"task_id": leg.task_id, "outcome": "arrived"})
        self._next_leg(agent)
        if agent.going_home and self._current_leg(agent) is None:
            agent.going_home = False

    def _survivor_at(self, cell: Cell) -> SurvivorTruth | None:
        return next((s for s in self._truth.survivors.values() if s.cell == cell), None)

    def _look(self, cell: Cell, p_detect: float, p_false_alarm: float) -> bool:
        x, y = cell
        draw = self._look_draws[y, x, self._look_count[y, x] % _LOOK_DRAWS]
        self._look_count[y, x] += 1
        survivor = self._survivor_at(cell)
        if survivor is None or survivor.aided:
            return bool(draw < p_false_alarm)
        seen = bool(draw < p_detect * self._stress.detection)
        if seen and not survivor.discovered:
            survivor.discovered = True
            survivor.t_discovered = self._t
        return seen

    def _verify(self, agent: AgentTruth, leg: Leg) -> None:
        assert leg.target is not None
        elapsed = VERIFY_MAX_S - agent.dwell_left
        agent.dwell_left -= SIM_DT_S
        if elapsed % VERIFY_LOOK_S != 0.0:
            return
        sensor = sensor_for(agent.type_id, low_pass=True)
        assert sensor is not None
        reachable = max(abs(agent.pos[0] - leg.target[0]), abs(agent.pos[1] - leg.target[1])) <= 1.5
        outcome = "unresolved"
        if reachable:
            hit = self._look(leg.target, sensor.p_detect, sensor.p_false_alarm)
            given_survivor = sensor.p_detect if hit else 1.0 - sensor.p_detect
            given_empty = sensor.p_false_alarm if hit else 1.0 - sensor.p_false_alarm
            joint = given_survivor * agent.verify_posterior
            agent.verify_posterior = joint / (joint + given_empty * (1.0 - agent.verify_posterior))
            if agent.verify_posterior >= CONFIRM_THRESHOLD:
                outcome = "confirmed"
            elif agent.verify_posterior <= DISMISS_THRESHOLD:
                outcome = "dismissed"
        if outcome == "unresolved" and reachable and agent.dwell_left > 0.0:
            return
        self._send(
            agent,
            "TASK_DONE",
            {
                "task_id": leg.task_id,
                "outcome": outcome,
                "cell": leg.target,
                "posterior": round(agent.verify_posterior, 4),
                "urgency": self._assess(leg.target) if outcome == "confirmed" else None,
            },
        )
        self._next_leg(agent)

    def _assess(self, cell: Cell) -> str:
        """Triage from a close look. A mistaken confirmation yields a mistaken triage."""
        survivor = self._survivor_at(cell)
        if survivor is not None and not survivor.aided:
            return survivor.urgency
        draw = float(self._look_draws[cell[1], cell[0], -1])
        for urgency, share in URGENCY_PRIOR.items():
            draw -= share
            if draw < 0.0:
                return urgency
        return "stable"

    def _deliver(self, agent: AgentTruth, leg: Leg) -> None:
        assert leg.target is not None
        survivor = self._survivor_at(leg.target)
        reachable = max(abs(agent.pos[0] - leg.target[0]), abs(agent.pos[1] - leg.target[1])) <= 1.5
        if not reachable or agent.kits <= 0:
            outcome = "unreachable" if not reachable else "no_kit"
        elif survivor is None:
            outcome = "not_found"
        elif survivor.aided:
            outcome = "already_aided"
        else:
            survivor.aided = True
            survivor.t_aided = self._t
            survivor.aided_by = agent.id
            agent.kits -= 1
            outcome = "aided"
        self._send(
            agent,
            "TASK_DONE",
            {
                "task_id": leg.task_id,
                "outcome": outcome,
                "cell": leg.target,
                "t": self._t,
                "urgency": survivor.urgency if survivor is not None and outcome == "aided" else None,
            },
        )

    def _look_around(self, agent: AgentTruth, low_pass: bool) -> list[tuple[int, int, bool]]:
        """One look per cell per pass. Misses travel with telemetry, hits as their own message."""
        sensor = sensor_for(agent.type_id, low_pass)
        if sensor is None:
            return []
        misses: list[tuple[int, int, bool]] = []
        seen = self._last_look[agent.id]
        for cell in self._footprint(agent.cell, sensor.footprint_radius):
            if self._t - seen.get(cell, -math.inf) < RESCAN_INTERVAL_S:
                continue
            seen[cell] = self._t
            if self._look(cell, sensor.p_detect, sensor.p_false_alarm):
                self._send(agent, "DETECTION", {"cell": cell, "low_pass": low_pass})
            else:
                misses.append((cell[0], cell[1], low_pass))
        return misses

    def _see_terrain(self, agent: AgentTruth) -> list[tuple[int, int, str]]:
        """Report cells that no longer match the pre-quake map."""
        sensor = sensor_for(agent.type_id, low_pass=False)
        news = []
        known = self._reported[agent.id]
        for cell in self._footprint(agent.cell, sensor.footprint_radius if sensor else 1):
            x, y = cell
            kind = self._truth.realized_terrain[y][x]
            if kind != known.get(cell, self._truth.base_terrain[y][x]):
                known[cell] = kind
                news.append((x, y, kind))
        return news

    @staticmethod
    def _footprint(centre: Cell, radius: int) -> list[Cell]:
        cells = [
            (centre[0] + dx, centre[1] + dy) for dy in range(-radius, radius + 1) for dx in range(-radius, radius + 1)
        ]
        return [c for c in cells if in_grid(c)]
