/** Colours of DESIGN.md 3.2. The map stays dark in both themes: the city at night, with only the mission lit. */

export type Rgb = [number, number, number];

export const GROUND = "#0C1C2A";
export const INK = "#F2F6F8";
export const INK_3 = "#8FA6B5";
export const ATTENTION = "#FFB62E"; // Marigold, the roof of a Mumbai taxi
export const SAFETY = "#FF6A4D";
export const FACT = "#4FCB97";
export const POLICY = "#8DB8E0";
export const LINK = "#5AA9E6"; // Radio

export const TERRAIN: Record<string, string> = {
  road: "#29465B",
  open: "#122739",
  building: "#3D5D74",
  rubble: "#A8703F",
  water: "#1B6F96",
  base: "#0C1C2A",
};

const AGENTS: Record<string, string> = {
  "scout-1": "#7CCBFF",
  "scout-2": "#7FE3D2",
  "cargo-1": "#F6E27A",
  "rover-1": "#FFA88F",
  "relay-1": "#DCE7EE",
};

export const agentColour = (id: string): string => AGENTS[id] ?? INK;

export const rgb = (hex: string): Rgb => [
  parseInt(hex.slice(1, 3), 16),
  parseInt(hex.slice(3, 5), 16),
  parseInt(hex.slice(5, 7), 16),
];

/** Part of the way from one colour to another. */
export const mix = (from: string, to: string, share: number): Rgb => {
  const [a, b] = [rgb(from), rgb(to)];
  return [0, 1, 2].map((i) => Math.round((a[i] ?? 0) + share * ((b[i] ?? 0) - (a[i] ?? 0)))) as Rgb;
};

/** Belief is drawn relative to the most likely cell, because real values stay small. */
export const BELIEF_FLOOR = 0.02;
export const SMOKE_EDGE = 0.2; // Risk to drones starts here
export const SMOKE_CLOSED = 0.5; // The shield keeps drones out from here
