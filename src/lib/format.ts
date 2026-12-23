import type { Classification, Origin } from "../types";

const PLAN_NAMES: Record<string, string> = {
  "P-current": "Current plan",
  "P-repair": "Local repair",
  "P-resolve": "Full re-plan",
  "P-clear": "Smoke-clear routes",
  "P-direct": "Direct routes",
  "P-shed": "Rescues only",
};

const TYPE_NAMES: Record<string, string> = {
  scout_drone: "Scout drone",
  cargo_drone: "Cargo drone",
  ground_rover: "Ground rover",
  relay_drone: "Relay drone",
};

const ORIGIN_NAMES: Record<Origin, string> = {
  scheduled: "scheduled",
  simulated: "simulated",
  operator_injected: "injected",
};

const LABELS: Record<string, string> = {
  "scout-1": "S1",
  "scout-2": "S2",
  "cargo-1": "C1",
  "rover-1": "R1",
  "relay-1": "X1",
};

export const planName = (id: string): string => PLAN_NAMES[id] ?? id;
export const typeName = (id: string): string => TYPE_NAMES[id] ?? id;
export const originName = (origin: Origin): string => ORIGIN_NAMES[origin];
export const agentName = (id: string): string => id.charAt(0).toUpperCase() + id.slice(1);
export const agentLabel = (id: string): string => LABELS[id] ?? id.slice(0, 2);

export function clock(seconds: number): string {
  const whole = Math.max(0, Math.floor(seconds));
  return `${String(Math.floor(whole / 60)).padStart(2, "0")}:${String(whole % 60).padStart(2, "0")}`;
}

export const percent = (share: number): string => `${(100 * share).toFixed(0)}\u00a0%`;

/** Keeps a number and its percent sign on one line. */
export const unbroken = (text: string): string => text.replace(/(\d) %/g, "$1\u00a0%");

/** "search-C6-r1" becomes "search C6". */
export const taskLabel = (id: string): string => id.replace(/-r\d+$/, "").replace("-", " ");

/** "DELIVER" becomes "deliver", "BATTERY_FAULT" becomes "battery fault". */
export const plain = (code: string): string => code.toLowerCase().replaceAll("_", " ");

const COMPASS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"];
export const compass = (deg: number): string => COMPASS[Math.round(deg / 45) % 8] ?? "N";

export const TAG_COLOUR: Record<Classification, string> = {
  FACT: "text-fact",
  VALUE: "text-attention",
  POLICY: "text-policy",
  SAFETY: "text-safety",
};
