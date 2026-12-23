import { describe, expect, it } from "vitest";
import { ZoneCoordinateTransformer, lonLatToUtm43N } from "./coordinates";

// Expected values from pyproj 3.7.2, EPSG:4326 to EPSG:32643.
const KNOWN: [[number, number], [number, number]][] = [
  [
    [72.837, 19.1075],
    [272448.3173922773, 2114128.629796334],
  ],
  [
    [72.8147, 18.9067],
    [269825.13441620045, 2091926.8777363056],
  ],
  [
    [72.8464, 19.1197],
    [273454.21608746273, 2115467.099669891],
  ],
];

describe("map projection", () => {
  it.each(KNOWN)("agrees with pyproj at %j to a centimetre", (lonLat, utm) => {
    const [east, north] = lonLatToUtm43N(...lonLat);
    expect(Math.hypot(east - utm[0], north - utm[1])).toBeLessThan(0.01);
  });

  it("returns every grid corner to where it started", () => {
    const zone = new ZoneCoordinateTransformer(72.837, 19.1075);
    for (const [x, y] of [
      [0, 0],
      [64, 0],
      [64, 48],
      [0, 48],
      [31.5, 22.5],
    ] as const) {
      const [backX, backY] = zone.lonLatToGrid(...zone.gridToLonLat(x, y));
      expect(Math.hypot(backX - x, backY - y)).toBeLessThan(0.001);
    }
  });
});
