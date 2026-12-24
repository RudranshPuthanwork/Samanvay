import { describe, expect, it } from "vitest";
import { type Tag, lifts } from "./labels";

const tag = (id: string, x: number, y: number): Tag => ({ id, x, y, width: 60, height: 20 });

describe("labels", () => {
  it("leaves labels that do not touch where they are", () => {
    expect([...lifts([tag("a", 0, 0), tag("b", 80, 0), tag("c", 0, 40)]).values()]).toEqual([0, 0, 0]);
  });

  it("stacks labels on one place without overlap, the nearest at the bottom", () => {
    const tags = [tag("far", 10, 90), tag("near", 0, 100), tag("middle", 5, 95)];
    const up = lifts(tags);
    expect(up.get("near")).toBe(0);
    const rows = tags.map((t) => t.y - (up.get(t.id) ?? 0)).sort((a, b) => a - b);
    expect((rows[1] ?? 0) - (rows[0] ?? 0)).toBeGreaterThanOrEqual(20);
    expect((rows[2] ?? 0) - (rows[1] ?? 0)).toBeGreaterThanOrEqual(20);
  });
});
