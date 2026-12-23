import type { MissionPlan, MissionState, Scenario } from "../types";

export type View = "console" | "compare" | "walkthrough" | "results";
export type Source = "server" | "browser" | "recording";

const VIEWS: View[] = ["console", "compare", "walkthrough", "results"];
const SOURCES: Source[] = ["server", "browser", "recording"];
const FAMILIES = ["F1", "F2", "F3", "F4"] as const;
const ZONE_IDS = ["vile_parle_west", "andheri", "bandra", "dharavi", "colaba", "practice"];

/** What a link says. The mission engine checks the plan again before it runs anything. */
export interface Link {
  view: View;
  source: Source | null;
  recording: string | null;
  speed: number | null;
  plan: MissionPlan | null;
}

const pack = (value: unknown): string => {
  const bytes = new TextEncoder().encode(JSON.stringify(value));
  return btoa(Array.from(bytes, (b) => String.fromCharCode(b)).join(""))
    .replaceAll("+", "-")
    .replaceAll("/", "_")
    .replace(/=+$/, "");
};

function unpack(text: string): unknown {
  const raw = atob(text.replaceAll("-", "+").replaceAll("_", "/"));
  return JSON.parse(new TextDecoder().decode(Uint8Array.from(raw, (c) => c.charCodeAt(0))));
}

function readPlan(query: URLSearchParams): MissionPlan | null {
  const seed = Number(query.get("seed") ?? Number.NaN);
  if (!Number.isInteger(seed) || seed < 0 || seed > 999_999) return null;
  const extra: Partial<MissionPlan> = {};
  const packed = query.get("more");
  if (packed !== null) {
    try {
      Object.assign(extra, unpack(packed));
    } catch {
      return null; // Cut short on the way. Half a scenario would be another scenario.
    }
  }
  const zone = query.get("zone") ?? "";
  return {
    family: FAMILIES.find((f) => f === query.get("family")) ?? "F1",
    zone: ZONE_IDS.includes(zone) ? zone : "vile_parle_west",
    seed,
    rival: query.get("rival"),
    setup: extra.setup ?? {},
    inputs: extra.inputs ?? [],
  };
}

export function readLink(hash: string): Link {
  const query = new URLSearchParams(hash.replace(/^#/, ""));
  const speed = Number(query.get("speed") ?? 0);
  return {
    view: VIEWS.find((v) => v === query.get("view")) ?? "console",
    source: SOURCES.find((s) => s === query.get("run")) ?? null,
    recording: query.get("recording")?.replace(/[^a-z0-9-]/g, "") ?? null,
    speed: speed >= 1 && speed <= 20 ? speed : null,
    plan: readPlan(query),
  };
}

/** A link that starts the same mission and repeats every input at its time. */
export function writeLink(plan: MissionPlan, view: View = "console", speed = 1): string {
  const query = new URLSearchParams({ family: plan.family, zone: plan.zone, seed: String(plan.seed) });
  if (plan.rival !== null) query.set("rival", plan.rival);
  if (view !== "console") query.set("view", view);
  if (speed !== 1) query.set("speed", String(speed));
  if (Object.keys(plan.setup).length > 0 || plan.inputs.length > 0) {
    query.set("more", pack({ setup: plan.setup, inputs: plan.inputs }));
  }
  return `#${query.toString()}`;
}

export const planOf = (scenario: Scenario, mission: MissionState): MissionPlan => ({
  family: scenario.family,
  zone: scenario.zone,
  seed: scenario.seed,
  setup: scenario.setup,
  rival: scenario.rival,
  inputs: mission.inputs,
});
