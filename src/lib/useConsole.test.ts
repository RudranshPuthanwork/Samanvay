import { describe, expect, it } from "vitest";
import type { Frame, MissionState, Scenario, SimEvent } from "../types";
import { EMPTY, reduce } from "./useConsole";

const mission: MissionState = {
  phase: "running",
  objective: "Search sector B",
  phase_lines: [],
  unparsed: [],
  refusal: null,
  policy: { max_p_agent_loss: null, p1_fail_floor: 0.3, exchange_rate_agent_loss_vs_esa: null },
  speed: 1,
  duration_s: 1800,
  inputs: [],
};
const scenario: Scenario = {
  scenario_id: "F1_s0001",
  family: "F1",
  family_name: "Urban earthquake",
  setup: {},
  centre: [1, 0],
  fire: null,
  planner: "S",
  planner_name: "SAMANVAY",
  rival: null,
  seed: 1,
  zone: "practice",
  zone_name: "Practice grid",
  zone_mapped: false,
  zone_centre: [72.837, 19.1075],
  grid_size: [2, 1],
  base: [0, 0],
  roster: [],
};
const frame: Frame = {
  t: 0,
  agents: {},
  tasks: {},
  kpis: {
    expected_aid: null,
    aid_achieved: 0,
    survivors_aided: 0,
    p1_open: 0,
    p1_at_risk: 0,
    tti_s: null,
    escalations: 0,
    escalations_per_hour: null,
    agents_lost: 0,
    duplicate_tasks: 0,
  },
  wind: { deg: 0, mps: 0 },
  radio_edges: [],
  detections: [],
  plume: [[0.1, 0.2]],
  plume_forecast: [[0, 0]],
  belief_heatmap: [[0, 0]],
  terrain: [["open", "road"]],
  no_fly: [],
};
const event = (id: number, t: number): SimEvent => ({
  id,
  t,
  type: "TASK_DONE",
  source: "scout-1",
  data: {},
  origin: "simulated",
  text: "Done",
});
const started = reduce(EMPTY, { type: "SNAPSHOT", payload: { ...frame, ...scenario, mission } });
const tick = (t: number, events: SimEvent[] = []) =>
  ({ type: "TICK", payload: { t, events_this_tick: events } }) as const;

describe("console state", () => {
  it("keeps a grid the server did not resend", () => {
    const payload = { t: 1, plume: null, events_this_tick: [] } as unknown as Partial<Frame> & {
      events_this_tick: SimEvent[];
    };
    const next = reduce(started, { type: "TICK", payload });
    expect(next.frame?.t).toBe(1);
    expect(next.frame?.plume).toEqual([[0.1, 0.2]]);
  });

  it("shows an event once, even if it arrives twice", () => {
    const once = reduce(started, tick(1, [event(1, 1)]));
    expect(reduce(once, { type: "EVENTS", payload: [event(1, 1), event(2, 1)] }).events.map((e) => e.id)).toEqual([
      1, 2,
    ]);
  });

  it("keeps five minutes to look back on", () => {
    let state = started;
    for (let t = 1; t <= 400; t++) state = reduce(state, tick(t));
    expect(state.history[0]?.t).toBe(100);
    expect(state.history.at(-1)?.t).toBe(400);
  });

  it("forgets the old mission when a new snapshot comes", () => {
    const busy = reduce(reduce(started, tick(9, [event(1, 9)])), {
      type: "ERROR",
      payload: { message: "No", request: "" },
    });
    const fresh = reduce(busy, { type: "SNAPSHOT", payload: { ...frame, ...scenario, seed: 2, mission } });
    expect(fresh).toMatchObject({ events: [], notice: null, forecast: null, scenario: { seed: 2 } });
    expect(fresh.history).toHaveLength(1);
  });

  it("keeps both planners second by second", () => {
    const loaded = reduce(EMPTY, { type: "SNAPSHOT", payload: { ...frame, ...scenario, rival: "B1", mission } });
    const rival = { ...frame, planner: "B1", planner_name: "Nearest agent, re-planned", ended: false };
    const first = reduce(loaded, { type: "RIVAL", payload: rival });
    const kpis = { ...frame.kpis, aid_achieved: 1.5 };
    const next = reduce(reduce(first, tick(1)), {
      type: "RIVAL",
      payload: { t: 1, kpis, planner: "B1", planner_name: "Nearest agent, re-planned", ended: false },
    });
    expect(next.race.map((p) => [p.t, p.ours.aid, p.theirs.aid])).toEqual([
      [0, 0, 0],
      [1, 0, 1.5],
    ]);
    expect(next.rival?.plume).toEqual([[0.1, 0.2]]);
  });

  it("closes the question when the server says so", () => {
    const open = { ...started, escalation: { escalation_id: 1 } as never };
    expect(reduce(open, { type: "ESCALATION", payload: null }).escalation).toBeNull();
  });
});
