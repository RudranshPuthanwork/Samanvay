import { describe, expect, it } from "vitest";
import type { MissionPlan } from "../types";
import { readLink, writeLink } from "./link";

const plan: MissionPlan = {
  family: "F3",
  zone: "bandra",
  seed: 12,
  rival: "B2",
  setup: { wind_deg: 90, fleet: ["scout_drone", "ground_rover"] },
  inputs: [
    { t: 0, input: "submit", objective: "Search sector B, समन्वय" },
    { t: 41, input: "inject", event_type: "AFTERSHOCK", cell: [20, 11] },
  ],
};

describe("links", () => {
  it("carry a whole mission there and back", () => {
    const link = readLink(writeLink(plan, "compare", 5));
    expect(link).toEqual({ view: "compare", source: null, recording: null, speed: 5, plan });
  });

  it("stay short for a standard scenario", () => {
    const standard = { ...plan, rival: null, setup: {}, inputs: [] };
    expect(writeLink(standard)).toBe("#family=F3&zone=bandra&seed=12");
    expect(readLink("#family=F3&zone=bandra&seed=12").plan).toEqual(standard);
  });

  it("are ignored when they make no sense", () => {
    expect(readLink("").plan).toBeNull();
    expect(readLink("#seed=-4").plan).toBeNull();
    expect(readLink("#seed=4&more=%%%").plan).toBeNull();
    expect(readLink("#seed=4&zone=../../etc&family=F9&view=x&speed=900")).toMatchObject({
      view: "console",
      speed: null,
      plan: { family: "F1", zone: "vile_parle_west" },
    });
    expect(readLink("#run=recording&recording=../x").recording).toBe("x");
  });
});
