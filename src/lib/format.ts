import type { Classification, Origin } from "../types";

const PLAN_NAMES: Record<string, string> = {
  "P-current": "Current plan",
  "P-repair": "Local repair",
  "P-resolve": "Full re-plan",
  "P-clear": "Smoke-clear routes",
  "P-direct": "Direct routes",
  "P-shed": "Rescues only",
};

const ORIGIN_NAMES: Record<Origin, string> = {
  scheduled: "scheduled",
  simulated: "simulated",
  operator_injected: "injected",
};

const INITIALS: Record<string, string> = { scout: "S", cargo: "C", rover: "R", relay: "X" };

export const planName = (id: string): string => PLAN_NAMES[id] ?? id;
export const originName = (origin: Origin): string => ORIGIN_NAMES[origin];
export const agentName = (id: string): string => id.charAt(0).toUpperCase() + id.slice(1);

/** "scout-2" becomes "S2". A type nobody has named before keeps its first two letters. */
export function agentLabel(id: string): string {
  const [kind = id, number = ""] = id.split("-");
  return `${INITIALS[kind] ?? agentName(kind).slice(0, 2)}${number}`;
}

/** Text colour of an agent's name. Agents without a colour of their own use plain ink. */
export const agentInk = (id: string): string => `var(--agent-${id}, var(--color-ink))`;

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

/** With its sign and a real minus. */
export const signed = (value: number) => `${value < 0 ? "−" : "+"}${Math.abs(value).toFixed(2)}`;
