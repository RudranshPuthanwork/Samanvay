"""Inter-module schemas (Spec 5.3), version 2.4.

Changes are listed in ``docs/adr/0009-schema-2-2.md`` and ``docs/adr/0011-schema-2-3.md``. Every message that
crosses a module, the WebSocket or the disk is one of these models.
"""

from enum import Enum
from typing import Annotated, Any, Final, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

SCHEMA_VERSION: Final[str] = "2.4.0"


# -----------------------------------------------------------------------------
# Enums
# -----------------------------------------------------------------------------


class EventOrigin(str, Enum):
    SIMULATED = "simulated"
    SCHEDULED = "scheduled"
    OPERATOR_INJECTED = "operator_injected"
    JUDGE_INJECTED = "judge_injected"


class EventType(str, Enum):
    DETECTION = "DETECTION"
    AFTERSHOCK = "AFTERSHOCK"
    COMMS_LOSS = "COMMS_LOSS"
    COMMS_RESTORED = "COMMS_RESTORED"
    WEATHER_CHANGE = "WEATHER_CHANGE"
    BATTERY_FAULT = "BATTERY_FAULT"
    AGENT_FAILURE = "AGENT_FAILURE"
    LEASE_EXPIRED = "LEASE_EXPIRED"
    SURVIVOR_AIDED = "SURVIVOR_AIDED"
    SURVIVOR_CONFIRMED = "SURVIVOR_CONFIRMED"
    FALSE_ALARM_CLOSED = "FALSE_ALARM_CLOSED"
    TASK_DONE = "TASK_DONE"
    BLOCKAGE = "BLOCKAGE"
    AGENT_LOST = "AGENT_LOST"
    FLOOD_RISE = "FLOOD_RISE"
    DUPLICATE_WORK = "DUPLICATE_WORK"
    MISSION_STARTED = "MISSION_STARTED"
    MISSION_ENDED = "MISSION_ENDED"


class PriorityClass(str, Enum):
    P1 = "P1"  # Committed rescue on verified survivor
    P2 = "P2"  # Verification of a detection
    P3 = "P3"  # Systematic search


class TaskType(str, Enum):
    SEARCH = "SEARCH"
    VERIFY = "VERIFY"
    DELIVER = "DELIVER"
    RELAY = "RELAY"
    RTB = "RTB"
    HOLD = "HOLD"


class TaskStatus(str, Enum):
    PENDING = "pending"
    ASSIGNED = "assigned"
    EXECUTING = "executing"
    COMPLETED = "completed"
    SHED = "shed"
    FAILED = "failed"


class DecisionKind(str, Enum):
    ASSIGN = "ASSIGN"
    REASSIGN = "REASSIGN"
    REROUTE = "REROUTE"
    RELAY_MOVE = "RELAY_MOVE"
    SHED = "SHED"
    SWITCH_PLAN = "SWITCH_PLAN"
    ESCALATE = "ESCALATE"
    SHIELD_OVERRIDE = "SHIELD_OVERRIDE"
    LEASE_EXPIRE = "LEASE_EXPIRE"
    POLICY_SET = "POLICY_SET"
    OPERATOR_ORDER = "OPERATOR_ORDER"


class DecisionClassification(str, Enum):
    FACT = "FACT"
    VALUE = "VALUE"
    POLICY = "POLICY"
    SAFETY = "SAFETY"


# -----------------------------------------------------------------------------
# 5.3.1 ScenarioManifest
# -----------------------------------------------------------------------------


class MapManifest(BaseModel):
    model_config = ConfigDict(frozen=True)
    source: Literal["osm", "synthetic"]
    zone: str = "practice"
    grid: tuple[int, int] = (64, 48)
    cell_m: float = 10.0
    origin_latlon: tuple[float, float] = (19.1075, 72.8370)
    attribution: str = "© OpenStreetMap contributors (ODbL)"


class QuakeManifest(BaseModel):
    model_config = ConfigDict(frozen=True)
    epicentre_cell: tuple[int, int]
    intensity_decay_cells: float = 30.0


class SurvivorManifest(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: str
    cell: tuple[int, int]
    urgency: Literal["critical", "serious", "stable"]


class PlumeManifest(BaseModel):
    model_config = ConfigDict(frozen=True)
    source_cell: tuple[int, int] | None
    strength: float = 1.0
    wind_deg: float = 225.0
    wind_mps: float = 4.0


class ScheduledEventManifest(BaseModel):
    model_config = ConfigDict(frozen=True)
    t: float
    type: EventType
    cells: list[tuple[int, int]] = Field(default_factory=list)
    params: dict[str, Any] = Field(default_factory=dict)


class ScenarioManifest(BaseModel):
    model_config = ConfigDict(frozen=True)
    scenario_id: str
    family: Literal["F1", "F2", "F3", "F4"]
    seed: int
    map: MapManifest
    quake: QuakeManifest
    survivors: list[SurvivorManifest]
    plume: PlumeManifest
    scheduled_events: list[ScheduledEventManifest] = Field(default_factory=list)
    agents: list[str] = Field(default_factory=lambda: ["scout-1", "scout-2", "cargo-1", "rover-1", "relay-1"])


# -----------------------------------------------------------------------------
# 5.3.2 AgentState
# -----------------------------------------------------------------------------

AgentStatus = Literal["idle", "executing", "holding", "rtb", "charging", "unknown", "lost", "failed"]


class Lease(BaseModel):
    model_config = ConfigDict(frozen=True)
    task: str
    expires_t: float


class Payload(BaseModel):
    model_config = ConfigDict(frozen=True)
    capacity: int = 0
    carrying: list[str] = Field(default_factory=list)

    @property
    def kits(self) -> int:
        return len(self.carrying)


class AgentState(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: str
    type: str  # e.g., "scout_drone", "cargo_drone", "ground_rover", "relay_drone"
    pos: tuple[int, int]
    alt_band: int = 0  # 0 for ground, 1-3 for air
    battery: float = 1.0  # 0.0 to 1.0
    drain_rate_est: float = 0.0007
    reserve_required: float = 0.05
    status: AgentStatus = "idle"
    connected: bool = True
    last_heard_t: float = 0.0
    lease: Lease | None = None
    payload: Payload = Field(default_factory=Payload)
    route: list[tuple[int, int]] = Field(default_factory=list)
    ghost_route: list[tuple[int, int]] = Field(default_factory=list)
    queue: list[str] = Field(default_factory=list)


class Leg(BaseModel):
    """One step of an agent's committed plan: fly or drive the waypoints, then do the work."""

    model_config = ConfigDict(frozen=True)
    task_id: str
    kind: Literal["SEARCH", "VERIFY", "DELIVER", "RELAY", "RTB", "GOTO"]
    waypoints: list[tuple[int, int]]
    dwell_s: float = 0.0
    target: tuple[int, int] | None = None  # Cell the work applies to (VERIFY, DELIVER)
    prior: float = 0.0  # VERIFY: belief when the task was planned
    low_pass: bool = False  # Slower, closer look: smaller footprint, better sensor


# -----------------------------------------------------------------------------
# 5.3.3 Task
# -----------------------------------------------------------------------------


class ValueModel(BaseModel):
    model_config = ConfigDict(frozen=True)
    urgency: Literal["critical", "serious", "stable"] = "stable"
    p_real: float = 0.5


class Task(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: str
    type: TaskType
    priority_class: PriorityClass
    asr_phase: int = 1
    location: tuple[int, int]
    requires: list[str] = Field(default_factory=list)
    depends_on: list[str] = Field(default_factory=list)
    value_model: ValueModel = Field(default_factory=ValueModel)
    status: TaskStatus = TaskStatus.PENDING
    assigned_to: str | None = None
    created_by: str = "initial"
    created_t: float = 0.0
    shed: bool = False
    waypoints: list[tuple[int, int]] = Field(default_factory=list)  # SEARCH sweep path
    cells: list[tuple[int, int]] = Field(default_factory=list)  # SEARCH footprint
    low_pass: bool = False


# -----------------------------------------------------------------------------
# 5.3.4 Event
# -----------------------------------------------------------------------------


class Event(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: int
    t: float
    type: EventType
    source: str = "system"
    data: dict[str, Any] = Field(default_factory=dict)
    origin: EventOrigin = EventOrigin.SIMULATED
    text: str = ""  # Rendered by W6; the UI never composes event text itself


# -----------------------------------------------------------------------------
# 5.3.5 Forecast (W4 Foresight)
# -----------------------------------------------------------------------------


class LossPoint(BaseModel):
    """Where an agent is lost in some of the futures of a plan."""

    model_config = ConfigDict(frozen=True)
    agent_id: str
    cell: tuple[int, int]
    share: float  # Of all futures


class ForecastCandidate(BaseModel):
    model_config = ConfigDict(frozen=True)
    plan_id: str
    esa_mean: float
    esa_ci95: tuple[float, float]
    p_agent_loss: float
    p_agent_loss_ci95: tuple[float, float] = (0.0, 0.0)
    p_p1_fail: float
    tti_s: float | None = None  # Seconds from the forecast time, not an absolute time
    summary: str = ""  # What this plan does differently, from its assignments
    esa_samples: list[float] = Field(default_factory=list)  # One value per rollout
    routes: dict[str, list[tuple[int, int]]] = Field(default_factory=dict)
    losses: list[LossPoint] = Field(default_factory=list)
    shed_tasks: list[str] = Field(default_factory=list)


class PairedDelta(BaseModel):
    """Paired difference a minus b over shared rollouts."""

    model_config = ConfigDict(frozen=True)
    a: str
    b: str
    d_esa_mean: float = 0.0
    d_esa_ci95: tuple[float, float]
    d_ploss_ci95: tuple[float, float]
    d_p1fail_ci95: tuple[float, float] = (0.0, 0.0)


class Forecast(BaseModel):
    model_config = ConfigDict(frozen=True)
    epoch: int
    t: float
    n_rollouts: int = 64
    horizon_s: float = 600.0
    crn_seed: int
    candidates: list[ForecastCandidate]
    paired_deltas: list[PairedDelta] = Field(default_factory=list)
    classification: DecisionClassification
    recommended: str = ""  # Plan the rule picks; empty when a human must choose
    front: list[str] = Field(default_factory=list)
    mission_at_risk: bool = False
    p1_fail_by_task: dict[str, float] = Field(default_factory=dict)  # Recommended plan, else current
    reason: str


# -----------------------------------------------------------------------------
# 5.3.6 DecisionRecord
# -----------------------------------------------------------------------------


class OperatorChoice(BaseModel):
    model_config = ConfigDict(frozen=True)
    option: str
    t: float
    operator: str = "op-1"
    response_s: float | None = None


class DecisionRecord(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: int
    t: float
    kind: DecisionKind
    classification: DecisionClassification
    trigger_event: int | None = None
    forecast_epoch: int | None = None
    chosen: str | None = None
    options: list[str] = Field(default_factory=list)
    operator_choice: OperatorChoice | None = None
    explanation: str
    # Every number in the explanation comes from here, which is what the fidelity test checks.
    facts: dict[str, Any] = Field(default_factory=dict)
    agents: list[str] = Field(default_factory=list)
    cells: list[tuple[int, int]] = Field(default_factory=list)
    prev_hash: str
    hash: str


# -----------------------------------------------------------------------------
# 5.3.7 MissionSpec (DSL from W1)
# -----------------------------------------------------------------------------


class MissionPhase(BaseModel):
    model_config = ConfigDict(frozen=True)
    asr: int  # 1, 2, or 3
    area: str | None = None
    sectors: list[str] = Field(default_factory=list)
    goal: str | None = None
    priority: int = 1
    trigger: str | None = None
    spawn: list[str] = Field(default_factory=list)


class Constraint(BaseModel):
    model_config = ConfigDict(frozen=True)
    type: Literal["comms", "avoid", "geofence", "time"]
    rule: str | None = None
    hazard: str | None = None
    max_duration_s: float | None = None


class PolicyConfig(BaseModel):
    model_config = ConfigDict(frozen=True)
    max_p_agent_loss: float | None = None
    p1_fail_floor: float = Field(default=0.30, ge=0.0, le=1.0)
    # Expected aid the commander gives up to avoid one percentage point of agent-loss risk.
    # None means every value trade-off goes to the operator.
    exchange_rate_agent_loss_vs_esa: float | None = Field(default=None, ge=0.0, le=1.0)


class MissionSpec(BaseModel):
    model_config = ConfigDict(frozen=True)
    phases: list[MissionPhase]
    constraints: list[Constraint] = Field(default_factory=list)
    policy: PolicyConfig = Field(default_factory=PolicyConfig)


# -----------------------------------------------------------------------------
# 5.3.8 WebSocket messages: server to UI
# -----------------------------------------------------------------------------

MissionPhaseName = Literal["awaiting", "proposed", "running", "paused", "ended"]


class WSMessage(BaseModel):
    model_config = ConfigDict(frozen=True)
    type: str


class AgentTypeInfo(BaseModel):
    """Capability row shown in the Brief stage, read from the registry."""

    model_config = ConfigDict(frozen=True)
    agent_id: str
    type: str
    name: str
    symbol: Literal["scout", "cargo", "rover", "relay"]
    speed_mps: float
    endurance_min: float
    sensor: str
    radio_range_m: float
    payload_capacity: int


class MissionState(BaseModel):
    model_config = ConfigDict(frozen=True)
    phase: MissionPhaseName
    objective: str = ""
    spec: MissionSpec | None = None
    phase_lines: list[str] = Field(default_factory=list)
    unparsed: list[str] = Field(default_factory=list)
    refusal: str | None = None
    policy: PolicyConfig = Field(default_factory=PolicyConfig)
    speed: float = 1.0
    duration_s: float = 1800.0
    inputs: list[dict[str, Any]] = Field(default_factory=list)  # What the operator did, as in the run log


class DetectionView(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: str
    cell: tuple[int, int]
    posterior: float
    urgency: str | None = None
    status: str
    task_id: str | None = None


class KPIData(BaseModel):
    model_config = ConfigDict(frozen=True)
    expected_aid: float | None  # None before the first forecast
    aid_achieved: float = 0.0
    survivors_aided: int
    p1_open: int = 0
    p1_at_risk: int
    tti_s: float | None
    escalations: int = 0
    escalations_per_hour: float | None
    agents_lost: int
    duplicate_tasks: int = 0


class WorldView(BaseModel):
    """What the swarm currently believes. Never contains ground truth."""

    model_config = ConfigDict(frozen=True)
    t: float
    agents: dict[str, AgentState]
    tasks: dict[str, Task]
    kpis: KPIData
    wind: dict[str, float]
    radio_edges: list[tuple[str, str]]
    detections: list[DetectionView]
    # Grids are sent only when they change, to keep messages small.
    plume: list[list[float]] | None = None
    plume_forecast: list[list[float]] | None = None
    belief_heatmap: list[list[float]] | None = None
    terrain: list[list[str]] | None = None
    no_fly: list[tuple[int, int]] | None = None


class SnapshotPayload(WorldView):
    schema_version: str = SCHEMA_VERSION
    scenario_id: str
    family: str
    family_name: str
    seed: int
    setup: dict[str, Any]  # What was changed in the Scenario Lab
    centre: tuple[int, int]  # Epicentre, breach or fire: public from the start
    fire: tuple[int, int] | None
    planner: str
    planner_name: str
    rival: str | None = None
    zone: str
    zone_name: str
    zone_mapped: bool  # False for the practice grid, which is not a real place
    zone_centre: tuple[float, float]  # Longitude, latitude
    grid_size: tuple[int, int]
    base: tuple[int, int]
    mission: MissionState
    roster: list[AgentTypeInfo] = Field(default_factory=list)


class SnapshotMessage(WSMessage):
    type: Literal["SNAPSHOT"] = "SNAPSHOT"
    payload: SnapshotPayload


class TickPayload(WorldView):
    events_this_tick: list[Event] = Field(default_factory=list)


class TickMessage(WSMessage):
    type: Literal["TICK"] = "TICK"
    payload: TickPayload


class RivalPayload(WorldView):
    """The same disaster handled by another planner, second by second."""

    planner: str
    planner_name: str
    ended: bool = False


class RivalMessage(WSMessage):
    type: Literal["RIVAL"] = "RIVAL"
    payload: RivalPayload


class EventsMessage(WSMessage):
    """Event history for a client that connects mid-mission."""

    type: Literal["EVENTS"] = "EVENTS"
    payload: list[Event]


class MissionStateMessage(WSMessage):
    type: Literal["MISSION_STATE"] = "MISSION_STATE"
    payload: MissionState


class ErrorPayload(BaseModel):
    model_config = ConfigDict(frozen=True)
    message: str
    request: str = ""


class ErrorMessage(WSMessage):
    type: Literal["ERROR"] = "ERROR"
    payload: ErrorPayload


class ForecastMessage(WSMessage):
    type: Literal["FORECAST"] = "FORECAST"
    payload: Forecast


class DecisionMessage(WSMessage):
    type: Literal["DECISION"] = "DECISION"
    payload: DecisionRecord


class EscalationOption(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: str
    title: str
    tradeoff_summary: str
    esa_mean: float
    esa_ci95: tuple[float, float]
    p_agent_loss: float
    p_agent_loss_ci95: tuple[float, float]
    p_p1_fail: float
    routes: dict[str, list[tuple[int, int]]] = Field(default_factory=dict)
    losses: list[LossPoint] = Field(default_factory=list)
    is_default: bool = False


class EscalationPayload(BaseModel):
    model_config = ConfigDict(frozen=True)
    escalation_id: int
    opened_t: float
    trigger_reason: str
    deadline_t: float  # Simulated time at which the default executes
    default_option_id: str
    mission_at_risk: bool = False
    target_cell: tuple[int, int] | None = None
    options: list[EscalationOption]


class EscalationMessage(WSMessage):
    type: Literal["ESCALATION"] = "ESCALATION"
    payload: EscalationPayload | None  # None closes the dialog


class CommsQueueItem(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: str
    sender: str
    type: str
    priority: float
    waited_s: float


class CommsPayload(BaseModel):
    model_config = ConfigDict(frozen=True)
    t: float
    budget: int
    queue: list[CommsQueueItem]
    sent_this_tick: list[CommsQueueItem]


class CommsMessage(WSMessage):
    type: Literal["COMMS"] = "COMMS"
    payload: CommsPayload


# -----------------------------------------------------------------------------
# WebSocket messages: UI to server. Every inbound message is validated here.
# -----------------------------------------------------------------------------

Cell = tuple[Annotated[int, Field(ge=0, lt=64)], Annotated[int, Field(ge=0, lt=48)]]


class _Inbound(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class MissionSubmit(_Inbound):
    type: Literal["MISSION_SUBMIT"]
    objective: str = Field(min_length=1, max_length=2000)


class MissionConfirm(_Inbound):
    type: Literal["MISSION_CONFIRM"]


class MissionEnd(_Inbound):
    type: Literal["MISSION_END"]


InjectableEvent = Literal["DETECTION", "AFTERSHOCK", "COMMS_LOSS", "WEATHER_CHANGE", "BATTERY_FAULT", "AGENT_FAILURE"]


class InjectEvent(_Inbound):
    """One schema for every injected event. The server sets the origin."""

    type: Literal["INJECT_EVENT"]
    event_type: InjectableEvent
    cell: Cell | None = None
    agent_id: str | None = Field(default=None, max_length=40)
    duration_s: float = Field(default=60.0, gt=0.0, le=600.0)
    wind_deg: float | None = Field(default=None, ge=0.0, le=360.0)
    wind_mps: float | None = Field(default=None, ge=0.0, le=20.0)


class OperatorCommand(_Inbound):
    type: Literal["OPERATOR_COMMAND"]
    agent_id: str = Field(max_length=40)
    target_cell: Cell


class TaskOverride(_Inbound):
    type: Literal["TASK_OVERRIDE"]
    task_id: str = Field(max_length=80)
    agent_id: str = Field(max_length=40)


class EscalationResponse(_Inbound):
    type: Literal["ESCALATION_RESPONSE"]
    escalation_id: int
    chosen_option: str = Field(max_length=80)


class PolicySet(_Inbound):
    type: Literal["POLICY_SET"]
    policy: PolicyConfig


class SetNoFlyPolygon(_Inbound):
    type: Literal["SET_NO_FLY_POLYGON"]
    polygon: list[Cell] = Field(min_length=3, max_length=64)


class ScriptedInput(BaseModel):
    """One operator input at a set time: from a shared link, or planned in the Scenario Lab."""

    model_config = ConfigDict(extra="forbid")
    t: float = Field(ge=0.0, le=1800.0)
    input: Literal["submit", "confirm", "end", "policy", "no_fly", "command", "assign", "respond", "inject"]
    objective: str = Field(default="", max_length=2000)
    policy: PolicyConfig = Field(default_factory=PolicyConfig)
    polygon: list[tuple[int, int]] = Field(default_factory=list, max_length=100)
    agent_id: str | None = Field(default=None, max_length=40)
    target: tuple[int, int] = (0, 0)
    task_id: str = Field(default="", max_length=60)
    escalation_id: int = 0
    option: str = Field(default="", max_length=40)
    event_type: Literal["AFTERSHOCK", "DETECTION", "COMMS_LOSS", "BATTERY_FAULT", "AGENT_FAILURE", "WEATHER_CHANGE"] = (
        "DETECTION"
    )
    origin: Literal["operator_injected"] = "operator_injected"
    cell: tuple[int, int] | None = None
    duration_s: float | None = Field(default=None, gt=0.0, le=600.0)
    wind_deg: float | None = Field(default=None, ge=0.0, le=360.0)
    wind_mps: float | None = Field(default=None, ge=0.0, le=20.0)


class SimControl(_Inbound):
    type: Literal["SIM_CONTROL"]
    action: Literal["play", "pause", "speed", "reset"]
    speed: float = Field(default=1.0, ge=1.0, le=20.0)
    setup: dict[str, Any] | None = None  # Checked as a MissionSetup before it is used
    rival: str | None = Field(default=None, max_length=10)
    inputs: list[ScriptedInput] = Field(default_factory=list, max_length=400)
    seed: int = Field(default=42, ge=0, le=999_999)
    family: Literal["F1", "F2", "F3", "F4"] = "F1"
    zone: Literal["vile_parle_west", "andheri", "bandra", "dharavi", "colaba", "practice"] = "vile_parle_west"


InboundMessage = Annotated[
    Union[
        MissionSubmit,
        MissionConfirm,
        MissionEnd,
        InjectEvent,
        OperatorCommand,
        TaskOverride,
        EscalationResponse,
        PolicySet,
        SetNoFlyPolygon,
        SimControl,
    ],
    Field(discriminator="type"),
]
INBOUND: Final[TypeAdapter[InboundMessage]] = TypeAdapter(InboundMessage)
