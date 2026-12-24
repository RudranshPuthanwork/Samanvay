import { describe, expect, it } from "vitest";
import type { Detection, Frame, SimEvent } from "../types";
import { alive, at, newMoments, track } from "./motion";

const frame = (t: number, detections: Partial<Detection>[] = []) => ({ t, detections }) as unknown as Frame;
const nobody = () => false;

describe("a point on a route", () => {
  const route = track(
    [
      [0, 0],
      [4, 0],
      [4, 3],
    ],
    10,
    "#000000",
  );
  it("follows the corners", () => {
    expect(at(route, 0)).toEqual([0, 0]);
    expect(at(route, 2)).toEqual([2, 0]);
    expect(at(route, 5.5)).toEqual([4, 1.5]);
    expect(at(route, 99)).toEqual([4, 3]);
  });
});

describe("what has just happened", () => {
  const found = { id: "D1", cell: [3, 3] as [number, number], status: "unverified" as const };
  it("shows a new report, and each step after it once", () => {
    expect(newMoments(frame(1), frame(2, [found]), [], nobody, 0).map((m) => m.kind)).toEqual(["found"]);
    expect(newMoments(frame(2, [found]), frame(3, [found]), [], nobody, 0)).toEqual([]);
    const aided = { ...found, status: "aided" as const };
    expect(newMoments(frame(3, [found]), frame(4, [aided]), [], () => true, 0).map((m) => m.kind)).toEqual(["dropped"]);
  });
  it("shows an aftershock at its cell", () => {
    const shock = { t: 5, type: "AFTERSHOCK", data: { cell: [9, 8] } } as unknown as SimEvent;
    expect(newMoments(frame(4), frame(5), [shock], nobody, 7)).toEqual([{ kind: "quake", cell: [9, 8], born: 7 }]);
    expect(newMoments(frame(5), frame(6), [shock], nobody, 8)).toEqual([]);
  });
  it("shows nothing when the operator looks back or a mission is loaded", () => {
    expect(newMoments(null, frame(9, [found]), [], nobody, 0)).toEqual([]);
    expect(newMoments(frame(9), frame(4, [found]), [], nobody, 0)).toEqual([]);
    expect(newMoments(frame(1), frame(200, [found]), [], nobody, 0)).toEqual([]);
  });
  it("forgets", () => {
    expect(alive([{ kind: "found", cell: [0, 0], born: 0 }], 9)).toEqual([]);
  });
});
