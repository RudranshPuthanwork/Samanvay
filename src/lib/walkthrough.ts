import type { Cell, ClientMessage, DecisionRecord, MissionPlan, SimEvent } from "../types";
import type { ConsoleState } from "./useConsole";
import { agentName, clock, taskLabel, unbroken } from "./format";

export const WALKTHROUGH_PLAN: MissionPlan = {
  family: "F1",
  zone: "vile_parle_west",
  seed: 5,
  setup: {},
  rival: null,
  inputs: [],
};
export const WALKTHROUGH_SPEED = 5;

export const OBJECTIVE =
  "Assess the whole area, then search sectors B and C, deliver medkits to anyone found, keep everyone in contact, avoid the smoke.";

/** The newest event and decision when a step began, so a step only looks at what came after. */
export interface Mark {
  t: number;
  event: number;
  decision: number;
}

export const markOf = (state: ConsoleState): Mark => ({
  t: state.frame?.t ?? 0,
  event: state.events.at(-1)?.id ?? -1,
  decision: state.decisions.at(-1)?.id ?? -1,
});

/** One step. The captions quote the running mission, so a different run gives different captions. */
export interface Beat {
  title: string;
  stage: "brief" | "operate";
  /** What the step does to the mission. Everything after that is the system's own response. */
  act?: (state: ConsoleState) => ClientMessage[];
  /** The mission runs until this holds, then pauses. Without it nothing runs. */
  until?: (state: ConsoleState, since: Mark) => boolean;
  waiting?: string;
  text: (state: ConsoleState, since: Mark) => string;
}

const eventAfter = (state: ConsoleState, since: Mark, ...types: string[]): SimEvent | undefined =>
  state.events.find((e) => e.id > since.event && types.includes(e.type));
const decisionAfter = (
  state: ConsoleState,
  since: Mark,
  test: (d: DecisionRecord) => boolean,
): DecisionRecord | undefined => state.decisions.find((d) => d.id > since.decision && test(d));

/** The ground agent, or whichever agent has the longest way to go. */
function traveller(state: ConsoleState) {
  const agents = Object.values(state.frame?.agents ?? {}).filter((a) => a.connected && a.queue.length > 0);
  return agents.find((a) => a.alt_band === 0) ?? agents.sort((a, b) => b.route.length - a.route.length)[0];
}

/** A cell on its way, far enough ahead that a detour is possible. */
function ahead(state: ConsoleState): Cell {
  const agent = traveller(state);
  const [x, y] = agent?.pos ?? [0, 0];
  const cells = agent?.route.filter(([cx, cy]) => Math.hypot(cx - x, cy - y) >= 4) ?? [];
  return cells[0] ?? [24, 24];
}

function thickestSmoke(state: ConsoleState): Cell {
  let best: Cell = [32, 22];
  let high = 0;
  state.frame?.plume.forEach((row, y) =>
    row.forEach((level, x) => {
      if (level > high) [high, best] = [level, [x, y]];
    }),
  );
  return best;
}

function flier(state: ConsoleState): string {
  const agents = Object.values(state.frame?.agents ?? {});
  return agents.find((a) => a.alt_band > 0 && a.alt_band < 4 && a.connected)?.id ?? "scout-1";
}

export const BEATS: Beat[] = [
  {
    title: "The situation",
    stage: "brief",
    text: () =>
      "Streets and buildings of Vile Parle West are real. The earthquake is simulated. Five drones and robots wait at the base. The question is how to run them as one team, and which decisions a machine should take alone.",
  },
  {
    title: "The order",
    stage: "brief",
    act: () => [{ type: "MISSION_SUBMIT", objective: OBJECTIVE }],
    text: () =>
      "One written order. A fixed grammar turns it into three phases, shown under the text, and nothing starts until a person confirms. Next confirms it.",
  },
  {
    title: "The start",
    stage: "operate",
    act: () => [{ type: "MISSION_CONFIRM" }],
    until: (state) => (state.frame?.t ?? 0) >= 15,
    waiting: "Running until 00:15.",
    text: (state) =>
      `The log on the right shows who took what, and who was next best. The shading is where a survivor is likely, and it fades where the scouts have looked. The planner never gets the true positions. ${Object.keys(state.frame?.agents ?? {}).length} agents are out.`,
  },
  {
    title: "A find",
    stage: "operate",
    until: (state, since) => eventAfter(state, since, "SURVIVOR_CONFIRMED") !== undefined,
    waiting: "Running until a survivor is confirmed.",
    text: (state, since) => {
      const found = eventAfter(state, since, "SURVIVOR_CONFIRMED");
      const report = state.events.find(
        (e) => e.type === "DETECTION" && String(e.data.cell) === String(found?.data.cell),
      );
      return `${report?.text ?? "A scout reported a possible survivor"}. That was not enough to send aid, so a closer look came first. ${found?.text ?? ""}. Only now does a delivery exist.`;
    },
  },
  {
    title: "The question",
    stage: "operate",
    until: (state) => state.escalation !== null,
    waiting: "Running until two plans trade aid against risk.",
    text: (state) =>
      state.escalation
        ? "Two plans, and neither is better on everything: one brings more aid, the other risks fewer agents. That is a judgement about values, so it comes to you. Choose in the panel, or press Next and the safe default runs when the time is up."
        : "The question is answered. The log says who decided: you, or the default after 45 seconds.",
  },
  {
    title: "A false alarm",
    stage: "operate",
    until: (state, since) => eventAfter(state, since, "FALSE_ALARM_CLOSED") !== undefined && state.escalation === null,
    waiting: "Running until a report turns out to be wrong.",
    text: (state, since) =>
      `${eventAfter(state, since, "FALSE_ALARM_CLOSED")?.text ?? "A report turned out to be wrong"}. Sensors make mistakes, so a first report is a probability, never a fact. No kit was wasted on it. The question is closed too: the log says whether you answered or the default ran.`,
  },
  {
    title: "An aftershock, injected",
    stage: "operate",
    act: (state) => [{ type: "INJECT_EVENT", event_type: "AFTERSHOCK", cell: ahead(state) }],
    until: (state, since) =>
      decisionAfter(state, since, (d) => d.kind === "SWITCH_PLAN") !== undefined ||
      (state.frame?.t ?? 0) >= since.t + 15,
    waiting: "Rubble is falling on a road. Running until the plan has answered.",
    text: (state, since) => {
      const answer = decisionAfter(state, since, (d) => d.kind === "SWITCH_PLAN");
      return answer
        ? `We injected this one, and the log marks it so. The answer at ${clock(answer.t)}: ${unbroken(answer.explanation)}`
        : "We injected this one, and the log marks it so. Every plan was forecast again with the new rubble, and none was credibly better, so the current one stays. The Foresight panel shows the comparison. Nobody was asked, because there was nothing to weigh.";
    },
  },
  {
    title: "Silence, injected",
    stage: "operate",
    act: (state) => [{ type: "INJECT_EVENT", event_type: "COMMS_LOSS", agent_id: traveller(state)?.id ?? "rover-1" }],
    until: (state, since) => (state.frame?.t ?? 0) >= since.t + 4,
    waiting: "Cutting one agent off.",
    text: (state) => {
      const silent = Object.values(state.frame?.agents ?? {}).find((a) => !a.connected && a.lease);
      return silent?.lease
        ? `${agentName(silent.id)} is out of contact. Its task, ${taskLabel(silent.lease.task)}, stays reserved until ${clock(silent.lease.expires_t)}, because it is probably still working. Giving it away at once would send two agents to one place.`
        : "An agent out of contact keeps its task for a set time, because it is probably still working. Giving it away at once would send two agents to one place.";
    },
  },
  {
    title: "The shield",
    stage: "operate",
    act: (state) => [{ type: "OPERATOR_COMMAND", agent_id: flier(state), target_cell: thickestSmoke(state) }],
    until: (state, since) =>
      state.notice !== null ||
      decisionAfter(state, since, (d) => d.classification === "SAFETY") !== undefined ||
      (state.frame?.t ?? 0) >= since.t + 10,
    waiting: "Ordering a drone into the thickest smoke.",
    text: (state, since) => {
      const refusal = decisionAfter(state, since, (d) => d.classification === "SAFETY");
      return `We ordered a drone into the thickest smoke. ${unbroken(refusal?.explanation ?? state.notice ?? "The shield did not let it through.")} The shield is separate code that checks every command, also yours.`;
    },
  },
  {
    title: "Your turn",
    stage: "operate",
    text: (state) =>
      `Survivors aided so far: ${state.frame?.kpis.survivors_aided ?? 0}, with aid worth ${(state.frame?.kpis.aid_achieved ?? 0).toFixed(2)}. ${state.frame?.kpis.agents_lost === 0 ? "No agent lost." : ""} Leave the walkthrough and the mission is yours: the row at the bottom injects events. Ending it opens the debrief, the true positions and the evaluation.`,
  },
];
