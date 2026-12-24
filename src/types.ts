/** Messages of schema 2.4, as defined in samanvay/core/models.py. */

export type Cell = [number, number];
export type Grid = number[][];
export type Phase = "awaiting" | "proposed" | "running" | "paused" | "ended";
export type Classification = "FACT" | "VALUE" | "POLICY" | "SAFETY";
export type Origin = "scheduled" | "simulated" | "operator_injected";

export interface AgentState {
  id: string;
  type: string;
  pos: Cell;
  alt_band: number;
  battery: number;
  reserve_required: number;
  status: "idle" | "executing" | "holding" | "rtb" | "charging" | "unknown" | "lost" | "failed";
  connected: boolean;
  last_heard_t: number;
  lease: { task: string; expires_t: number } | null;
  payload: { capacity: number; carrying: string[] };
  route: Cell[];
  ghost_route: Cell[];
  queue: string[];
}

export interface Task {
  id: string;
  type: "SEARCH" | "VERIFY" | "DELIVER" | "RELAY";
  priority_class: "P1" | "P2" | "P3";
  location: Cell;
  status: string;
  assigned_to: string | null;
}

export interface KPIData {
  expected_aid: number | null;
  aid_achieved: number;
  survivors_aided: number;
  p1_open: number;
  p1_at_risk: number;
  tti_s: number | null;
  escalations: number;
  escalations_per_hour: number | null;
  agents_lost: number;
  duplicate_tasks: number;
}

export interface Detection {
  id: string;
  cell: Cell;
  posterior: number;
  urgency: string | null;
  status: string;
  task_id: string | null;
}

/** What the swarm believes at one moment. */
export interface Frame {
  t: number;
  agents: Record<string, AgentState>;
  tasks: Record<string, Task>;
  kpis: KPIData;
  wind: { deg: number; mps: number };
  radio_edges: [string, string][];
  detections: Detection[];
  plume: Grid;
  plume_forecast: Grid;
  belief_heatmap: Grid;
  terrain: string[][];
  no_fly: Cell[];
}

export interface PolicyConfig {
  max_p_agent_loss: number | null;
  p1_fail_floor: number;
  exchange_rate_agent_loss_vs_esa: number | null;
}

export interface MissionState {
  phase: Phase;
  objective: string;
  phase_lines: string[];
  unparsed: string[];
  refusal: string | null;
  policy: PolicyConfig;
  speed: number;
  duration_s: number;
  inputs: ScriptedInput[]; // What the operator did so far
}

/** One operator input at a set time, in the form the run log uses. */
export interface ScriptedInput {
  t: number;
  input: "submit" | "confirm" | "end" | "policy" | "no_fly" | "command" | "assign" | "respond" | "inject";
  event_type?: InjectableEvent;
  cell?: Cell | null;
  agent_id?: string | null;
  duration_s?: number | null;
  wind_deg?: number | null;
  wind_mps?: number | null;
  [field: string]: unknown;
}

export interface RosterRow {
  agent_id: string;
  type: string;
  name: string;
  symbol: "scout" | "cargo" | "rover" | "relay";
  speed_mps: number;
  endurance_min: number;
  sensor: string;
  radio_range_m: number;
  payload_capacity: number;
}

export type Family = "F1" | "F2" | "F3" | "F4";

/** An agent type declared as data. The server checks it before the planner sees it. */
export interface AgentTypeDeclaration {
  id: string;
  name: string;
  moves: "air" | "ground";
  skills: string[];
  crosses: string[];
  speed_mps: number;
  endurance_min: number;
  radio_range_m: number;
  kits: number;
  sensor: { footprint_radius: number; p_detect: number; p_false_alarm: number } | null;
}

export type Urgency = "critical" | "serious" | "stable";

/** Changes made in the Scenario Lab. What is left out keeps its standard value. */
export interface MissionSetup {
  centre?: Cell;
  fire?: Cell;
  wind_deg?: number;
  wind_mps?: number;
  fleet?: string[];
  declared?: AgentTypeDeclaration[];
  rubble?: Cell[];
  water?: Cell[];
  survivors?: { cell: Cell; urgency: Urgency }[];
}

/** Everything needed to start a mission, and to start the same one again. */
export interface MissionPlan {
  family: Family;
  zone: string;
  seed: number;
  setup: MissionSetup;
  rival: string | null;
  inputs: ScriptedInput[];
}

export interface Scenario {
  scenario_id: string;
  family: Family;
  family_name: string;
  seed: number;
  setup: MissionSetup;
  centre: Cell;
  fire: Cell | null;
  planner: string;
  planner_name: string;
  rival: string | null;
  zone: string;
  zone_name: string;
  zone_mapped: boolean;
  zone_centre: [number, number]; // Longitude, latitude
  grid_size: Cell;
  base: Cell;
  roster: RosterRow[];
}

export interface SimEvent {
  id: number;
  t: number;
  type: string;
  source: string;
  data: Record<string, unknown>;
  origin: Origin;
  text: string;
}

export interface DecisionRecord {
  id: number;
  t: number;
  kind: string;
  classification: Classification;
  explanation: string;
  agents: string[];
  cells: Cell[];
  hash: string;
}

/** Where an agent is lost in some of the futures of a plan. */
export interface LossPoint {
  agent_id: string;
  cell: Cell;
  share: number;
}

/** What the plan under discussion would do, drawn on the map. */
export interface Preview {
  routes: Cell[][];
  losses: LossPoint[];
}

export interface ForecastCandidate {
  plan_id: string;
  esa_mean: number;
  esa_ci95: [number, number];
  p_agent_loss: number;
  p_p1_fail: number;
  summary: string;
  esa_samples: number[];
  routes: Record<string, Cell[]>;
  losses: LossPoint[];
}

export interface Forecast {
  epoch: number;
  t: number;
  n_rollouts: number;
  horizon_s: number;
  crn_seed: number;
  candidates: ForecastCandidate[];
  classification: Classification;
  recommended: string;
  front: string[];
  reason: string;
}

export interface EscalationOption {
  id: string;
  title: string;
  tradeoff_summary: string;
  esa_mean: number;
  esa_ci95: [number, number];
  p_agent_loss: number;
  p_agent_loss_ci95: [number, number];
  p_p1_fail: number;
  routes: Record<string, Cell[]>;
  losses: LossPoint[];
  is_default: boolean;
}

export interface Escalation {
  escalation_id: number;
  opened_t: number;
  trigger_reason: string;
  deadline_t: number;
  default_option_id: string;
  mission_at_risk: boolean;
  target_cell: Cell | null;
  options: EscalationOption[];
}

export interface CommsItem {
  id: string;
  sender: string;
  type: string;
  priority: number;
  waited_s: number;
}

export interface Comms {
  t: number;
  budget: number;
  queue: CommsItem[];
  sent_this_tick: CommsItem[];
}

/** The rival planner's world. Same shape as ours, so the same map draws it. */
export type Rival = Frame & { planner: string; planner_name: string; ended: boolean };

export interface PlannerResult {
  planner: string;
  name: string;
  aided: number;
  survivors: number;
  aid: number;
  agents_out: number;
  duplicate_tasks: number;
  questions: number;
}

export interface Report {
  scenario_id: string;
  objective: string;
  duration_s: number;
  planned_s: number;
  result: PlannerResult;
  rival: PlannerResult | null;
  agents: { id: string; status: string; battery: number }[];
  survivors: {
    id: string;
    cell: Cell;
    urgency: string;
    detected_t: number | null;
    aided_t: number | null;
    aided_by: string | null;
  }[];
  decisions: DecisionRecord[];
  log: {
    saved: boolean;
    ok: boolean;
    file: string | null;
    checks: { name: string; ok: boolean; detail: string }[];
  };
}

export type ServerMessage =
  | { type: "SNAPSHOT"; payload: Frame & Scenario & { mission: MissionState } }
  | { type: "TICK"; payload: Partial<Frame> & { events_this_tick: SimEvent[] } }
  | { type: "RIVAL"; payload: Partial<Frame> & { planner: string; planner_name: string; ended: boolean } }
  | { type: "EVENTS"; payload: SimEvent[] }
  | { type: "MISSION_STATE"; payload: MissionState }
  | { type: "ERROR"; payload: { message: string; request: string } }
  | { type: "FORECAST"; payload: Forecast }
  | { type: "DECISION"; payload: DecisionRecord }
  | { type: "ESCALATION"; payload: Escalation | null }
  | { type: "COMMS"; payload: Comms };

export type InjectableEvent =
  "AFTERSHOCK" | "DETECTION" | "COMMS_LOSS" | "BATTERY_FAULT" | "AGENT_FAILURE" | "WEATHER_CHANGE";

export type ClientMessage =
  | { type: "MISSION_SUBMIT"; objective: string }
  | { type: "MISSION_CONFIRM" }
  | { type: "MISSION_END" }
  | {
      type: "INJECT_EVENT";
      event_type: InjectableEvent;
      cell?: Cell;
      agent_id?: string;
      wind_deg?: number;
      wind_mps?: number;
    }
  | { type: "OPERATOR_COMMAND"; agent_id: string; target_cell: Cell }
  | { type: "TASK_OVERRIDE"; task_id: string; agent_id: string }
  | { type: "ESCALATION_RESPONSE"; escalation_id: number; chosen_option: string }
  | { type: "POLICY_SET"; policy: PolicyConfig }
  | { type: "SET_NO_FLY_POLYGON"; polygon: Cell[] }
  | { type: "SIM_CONTROL"; action: "play" | "pause" }
  | { type: "SIM_CONTROL"; action: "speed"; speed: number }
  | ({ type: "SIM_CONTROL"; action: "reset" } & MissionPlan);

/** What the next click on the map will do. */
export type MapAction =
  | { kind: "inject"; event: "AFTERSHOCK" | "DETECTION" }
  | { kind: "order"; agent: string }
  | { kind: "no_fly"; corners: Cell[] };

export interface MapLayers {
  belief: boolean;
  smoke: boolean;
  forecast: boolean;
  radio: boolean;
  routes: boolean;
}

/** Something placed by hand in the Scenario Lab. */
export interface Pin {
  cell: Cell;
  kind: "epicentre" | "fire" | "rubble" | "water" | "survivor";
  label: string;
}

/** Props shared by the 3D map and the 2D plate, so either can stand in for the other. */
export interface MapProps {
  frame: Frame;
  scenario: Scenario;
  layers: MapLayers;
  selected: string | null;
  trails: Record<string, Cell[]>;
  preview: Preview | null;
  draft: Cell[];
  focus: Cell | null;
  picking: boolean;
  pins?: Pin[];
  events?: SimEvent[]; // To show an aftershock as it happens
  glideMs: number;
  onCell: (cell: Cell) => void;
  onHover: (cell: Cell | null) => void;
  onAgent: (id: string | null) => void;
}
