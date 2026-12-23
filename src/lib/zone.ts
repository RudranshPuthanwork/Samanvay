import { useEffect, useState } from "react";
import type { Cell } from "../types";
import { type ZoneMeta, ZoneCoordinateTransformer } from "../utils/coordinates";

type LonLat = [number, number];

export const transformerFor = (centre: LonLat): ZoneCoordinateTransformer =>
  new ZoneCoordinateTransformer(centre[0], centre[1]);

/** A mapped building. `coords` are in grid cells, `height_m` is estimated where nobody has mapped it. */
export interface Footprint {
  coords: LonLat[];
  lonlat: LonLat[];
  height_m: number;
}

export interface Building extends Footprint {
  cells: Cell[];
}

function useJson<T>(url: string | null, empty: T): T {
  const [loaded, setLoaded] = useState<{ url: string; value: T } | null>(null);
  useEffect(() => {
    if (url === null) return;
    const stop = new AbortController();
    fetch(url, { signal: stop.signal })
      .then((r) => (r.ok ? (r.json() as Promise<T>) : Promise.reject(new Error(r.statusText))))
      .then((value) => setLoaded({ url, value }))
      .catch(() => undefined); // The map works without it: the cells are still drawn
    return () => stop.abort();
  }, [url]);
  return loaded !== null && loaded.url === url ? loaded.value : empty;
}

const NO_ZONES: { zones: ZoneMeta[] } = { zones: [] };
const NO_BUILDINGS: { buildings: Footprint[] } = { buildings: [] };

/** The five prepared districts, for the city view. */
export const useZones = (): ZoneMeta[] => useJson("/zones.json", NO_ZONES).zones;

/** Building outlines of a mapped zone. */
export const useFootprints = (zone: string, mapped: boolean): Footprint[] =>
  useJson(mapped ? `/zones/${zone}.json` : null, NO_BUILDINGS).buildings;

function inside([x, y]: LonLat, ring: LonLat[]): boolean {
  let within = false;
  ring.forEach(([x1, y1], i) => {
    const [x2, y2] = ring[(i + 1) % ring.length] ?? [x1, y1];
    if (y1 > y !== y2 > y && x < ((x2 - x1) * (y - y1)) / (y2 - y1) + x1) within = !within;
  });
  return within;
}

/** Finds the simulation cells under each building. Buildings centred outside the grid are dropped. */
export function placeBuildings(footprints: Footprint[], [cols, rows]: Cell): Building[] {
  return footprints.flatMap((shape) => {
    const xs = shape.coords.map((p) => p[0]);
    const ys = shape.coords.map((p) => p[1]);
    const [left, right, top, bottom] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
    const middle: Cell = [Math.floor((left + right) / 2), Math.floor((top + bottom) / 2)];
    if (middle[0] < 0 || middle[1] < 0 || middle[0] >= cols || middle[1] >= rows) return [];
    const cells: Cell[] = [];
    for (let y = Math.max(0, Math.floor(top)); y <= Math.min(rows - 1, bottom); y += 1) {
      for (let x = Math.max(0, Math.floor(left)); x <= Math.min(cols - 1, right); x += 1) {
        if (inside([x + 0.5, y + 0.5], shape.coords)) cells.push([x, y]);
      }
    }
    return [{ ...shape, cells: cells.length > 0 ? cells : [middle] }];
  });
}

/** Share of a building's cells that are known to be rubble, 0 to 1. */
export const damage = (building: Building, terrain: string[][]): number =>
  building.cells.filter(([x, y]) => terrain[y]?.[x] === "rubble").length / building.cells.length;
