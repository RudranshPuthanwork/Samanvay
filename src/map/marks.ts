import type { Cell, Frame, MapProps, Scenario } from "../types";
import { agentLabel } from "../lib/format";
import type { Symbol } from "./symbols";
import { BELIEF_FLOOR, type Palette, agentColour } from "./palette";

const REPORTED = 0.25; // The planner sends an agent to check a cell from here
const PARKED_CELLS = 1.5;

/** One labelled symbol on the map. Positions are cell indices. */
export interface Mark {
  id: string;
  agent: string | null;
  cell: Cell;
  symbol: Symbol;
  colour: string;
  label: string;
  labelColour: string;
  band: number;
  nudge: number; // Sideways step in symbol widths, for agents that share a cell or stand on the pads
}

export function agentMarks(frame: Frame, scenario: Scenario, selected: string | null, palette: Palette): Mark[] {
  const sharing = new Map<string, number>();
  const base: Mark = {
    id: "base",
    agent: null,
    cell: scenario.base,
    symbol: "base",
    colour: palette.ink3,
    label: "BS",
    labelColour: palette.ink3,
    band: 0,
    nudge: 0,
  };
  const agents = Object.values(frame.agents).map((agent) => {
    const [bx, by] = scenario.base;
    const parked = Math.max(Math.abs(agent.pos[0] - bx), Math.abs(agent.pos[1] - by)) <= PARKED_CELLS;
    const cell = parked ? scenario.base : agent.pos;
    const key = cell.join();
    const nudge = sharing.get(key) ?? (parked ? 1 : 0);
    sharing.set(key, nudge + 1);
    const gone = agent.status === "lost" || agent.status === "failed";
    return {
      id: agent.id,
      agent: agent.id,
      cell,
      symbol: scenario.roster.find((row) => row.agent_id === agent.id)?.symbol ?? "rover",
      colour: gone ? palette.safety : agent.id === selected ? palette.accent : agentColour(palette, agent.id),
      label: `${agentLabel(agent.id)}${gone ? " out" : agent.connected ? "" : " silent"}`,
      labelColour: gone || !agent.connected ? palette.safety : palette.ink,
      band: gone || parked ? 0 : agent.alt_band,
      nudge,
    };
  });
  return [base, ...agents];
}

export function survivorMarks(frame: Frame, palette: Palette): Mark[] {
  return frame.detections
    .filter((d) => d.status !== "false_alarm")
    .map((d) => {
      const confirmed = d.status !== "unverified";
      const aided = d.status === "aided";
      return {
        id: d.id,
        agent: null,
        cell: d.cell,
        symbol: confirmed ? "confirmed" : "unconfirmed",
        colour: aided ? palette.fact : confirmed ? palette.safety : palette.attention,
        label: aided ? "aided" : confirmed ? (d.urgency ?? "confirmed") : `${(100 * d.posterior).toFixed(0)} %`,
        labelColour: palette.ink,
        band: 0,
        nudge: 0,
      };
    });
}

/** Agents whose routes are drawn: all of them, or only the selected one. */
export function routes({ frame, selected }: Pick<MapProps, "frame" | "selected">): { id: string; path: Cell[] }[] {
  return Object.values(frame.agents)
    .filter((a) => a.route.length > 1 && (selected === null || a.id === selected))
    .map((a) => ({ id: a.id, path: [a.pos, ...a.route.slice(nearest(a.route, a.pos))] }));
}

/** Index of the route point closest to the agent, so the part already flown is not drawn. */
function nearest(route: Cell[], pos: Cell): number {
  let best = 0;
  route.forEach(([x, y], i) => {
    const [bx, by] = route[best] ?? pos;
    if (Math.hypot(x - pos[0], y - pos[1]) <= Math.hypot(bx - pos[0], by - pos[1])) best = i;
  });
  return best;
}

/** Highest belief among cells still in doubt. Reported cells have their own marks and would swamp the shading. */
export function searchPeak(grid: number[][]): number {
  return grid.reduce((high, row) => Math.max(high, ...row.filter((v) => v < REPORTED)), BELIEF_FLOOR);
}

const CROSS = 0.6; // Half the width of the mark, in cells

/** Two strokes over the cell where an agent is lost in some future. */
export function cross([x, y]: Cell): [Cell[], Cell[]] {
  return [
    [
      [x - CROSS, y - CROSS],
      [x + CROSS, y + CROSS],
    ],
    [
      [x - CROSS, y + CROSS],
      [x + CROSS, y - CROSS],
    ],
  ];
}
