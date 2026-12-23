import { describe, expect, it } from "vitest";
import { damage, placeBuildings } from "./zone";

const box = (x0: number, y0: number, x1: number, y1: number): [number, number][] => [
  [x0, y0],
  [x1, y0],
  [x1, y1],
  [x0, y1],
];
const footprint = (coords: [number, number][]) => ({ coords, lonlat: coords, height_m: 10 });

describe("buildings on the grid", () => {
  it("covers the cells whose middle is inside the outline", () => {
    const [building] = placeBuildings([footprint(box(1, 1, 3, 2))], [4, 4]);
    expect(building?.cells).toEqual([
      [1, 1],
      [2, 1],
    ]);
  });
  it("gives a building smaller than a cell the cell it stands in", () => {
    const [building] = placeBuildings([footprint(box(2.1, 2.1, 2.3, 2.3))], [4, 4]);
    expect(building?.cells).toEqual([[2, 2]]);
  });
  it("leaves out buildings centred outside the grid", () => {
    expect(placeBuildings([footprint(box(-3, 0, 1, 1))], [4, 4])).toEqual([]);
  });
  it("reports damage only from cells known to be rubble", () => {
    const [building] = placeBuildings([footprint(box(0, 0, 2, 1))], [2, 1]);
    expect(building && damage(building, [["building", "building"]])).toBe(0);
    expect(building && damage(building, [["rubble", "building"]])).toBe(0.5);
  });
});
