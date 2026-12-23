/** Colours of DESIGN.md 3.2. The map stays dark in both themes, like a plotting table. */

export type Rgb = [number, number, number];

export const GROUND = "#101215";
export const INK = "#E8E6E1";
export const INK_3 = "#868D95";
export const ATTENTION = "#D8A24A";
export const SAFETY = "#CE5F51";
export const POLICY = "#8FA3B8";

export const TERRAIN: Record<string, string> = {
  road: "#3A424A",
  open: "#1B2025",
  building: "#2C3238",
  rubble: "#6B5B47",
  water: "#2E4A5A",
  base: "#101215",
};

const AGENTS: Record<string, string> = {
  "scout-1": "#B7C4CF",
  "scout-2": "#C9B99A",
  "cargo-1": "#9FBFA8",
  "rover-1": "#BFA3A0",
  "relay-1": "#A8B0B8",
};

export const agentColour = (id: string): string => AGENTS[id] ?? INK;

export const rgb = (hex: string): Rgb => [
  parseInt(hex.slice(1, 3), 16),
  parseInt(hex.slice(3, 5), 16),
  parseInt(hex.slice(5, 7), 16),
];

/** Belief is drawn relative to the most likely cell, because real values stay small. */
export const BELIEF_FLOOR = 0.02;
export const SMOKE_EDGE = 0.2; // Risk to drones starts here
export const SMOKE_CLOSED = 0.5; // The shield keeps drones out from here
