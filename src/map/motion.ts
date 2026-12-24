/**
 * What moves between two messages from the planner. Each movement shows something the planner has said:
 * which way a route goes, that a radio link is up, where a scout is looking, how the wind blows.
 */
import type { Layer } from "@deck.gl/core";
import { LineLayer, ScatterplotLayer } from "@deck.gl/layers";
import { SimpleMeshLayer } from "@deck.gl/mesh-layers";
import type { Cell, Detection, Frame, SimEvent } from "../types";
import { scatter } from "./air";
import { PARCEL, meshOf } from "./models";
import { type Palette, rgb } from "./palette";

type Point3 = [number, number, number];

/** A route as cells, with the distance from its start at each corner. */
export interface Track {
  cells: Cell[];
  along: number[];
  height: number; // Metres above the ground
  colour: string;
}

export function track(cells: Cell[], height: number, colour: string): Track {
  const along = [0];
  cells.slice(1).forEach(([x, y], i) => {
    const [px, py] = cells[i] ?? [x, y];
    along.push((along[i] ?? 0) + Math.hypot(x - px, y - py));
  });
  return { cells, along, height, colour };
}

/** The place at a distance from the start of a track. */
export function at({ cells, along }: Track, distance: number): Cell {
  const next = along.findIndex((d) => d >= distance);
  if (next <= 0) return (next === 0 ? cells[0] : cells.at(-1)) ?? [0, 0];
  const from: Cell = cells[next - 1] ?? [0, 0];
  const to: Cell = cells[next] ?? from;
  const [a, b] = [along[next - 1] ?? 0, along[next] ?? 0];
  const share = b === a ? 0 : (distance - a) / (b - a);
  return [from[0] + share * (to[0] - from[0]), from[1] + share * (to[1] - from[1])];
}

/** Something that happened, shown for a few seconds. */
export interface Moment {
  kind: "found" | "confirmed" | "dropped" | "aided" | "quake";
  cell: Cell;
  born: number; // Seconds, on the clock of the picture
}

const LASTS: Record<Moment["kind"], number> = { found: 1.6, confirmed: 2, dropped: 3.4, aided: 2.2, quake: 5 };
const FALL_S = 1.4;
const DROP_M = 70;

export const alive = (moments: Moment[], time: number): Moment[] =>
  moments.filter((m) => time - m.born < LASTS[m.kind]);

/** What is new in a frame. A jump in time, as when looking back, is not an event. */
export function newMoments(
  before: Frame | null,
  now: Frame,
  events: SimEvent[],
  flies: (d: Detection) => boolean,
  time: number,
): Moment[] {
  if (!before || now.t <= before.t || now.t - before.t > 30) return [];
  const known = new Map(before.detections.map((d) => [d.id, d.status]));
  const seen = now.detections.flatMap((d): Moment[] => {
    if (known.get(d.id) === d.status || d.status === "false_alarm") return [];
    const kind =
      d.status === "aided" ? (flies(d) ? "dropped" : "aided") : d.status === "confirmed" ? "confirmed" : "found";
    return [{ kind, cell: d.cell, born: time }];
  });
  const quakes = events.flatMap((e): Moment[] =>
    e.type === "AFTERSHOCK" && e.t > before.t && e.t <= now.t && Array.isArray(e.data.cell)
      ? [{ kind: "quake", cell: e.data.cell as Cell, born: time }]
      : [],
  );
  return [...seen, ...quakes];
}

export interface Scene {
  palette: Palette;
  place: (cell: Cell, height: number) => Point3;
  grid: Cell;
  routes: Track[];
  chosen: Track[]; // Routes of the plan in the question to the commander
  links: { from: Point3; to: Point3 }[];
  waiting: Cell[]; // Survivors found and not yet helped
  scouts: { id: string; colour: string }[]; // Those that are looking at the ground now
  whereIs: (id: string, now: number) => Cell | null;
  wind: { deg: number; mps: number };
  water: Cell[];
}

const SEE_THROUGH = { depthWriteEnabled: false } as const;
const ON_TOP = { depthCompare: "always", depthWriteEnabled: false } as const;
const PULSE_EVERY = 10; // Cells
const PULSE_SPEED = 6; // Cells a second
const MOST_PULSES = 160;
const LINK_S = 2.4;
const STREAKS = 64;
const STREAK_S = 5;
const WIND_M = 58;
const LOOK_CELLS = 2.5; // Half the width of a scout's look
const GLINTS = 90;
const BOX = meshOf(PARCEL);

const pulses = (tracks: Track[], time: number) =>
  tracks
    .flatMap((t) => {
      const length = t.along.at(-1) ?? 0;
      const count = Math.max(1, Math.floor(length / PULSE_EVERY));
      return Array.from({ length: count }, (_, i) => {
        const distance = (time * PULSE_SPEED + (i * length) / count) % Math.max(length, 0.01);
        return { cell: at(t, distance), height: t.height, colour: t.colour };
      });
    })
    .slice(0, MOST_PULSES);

/** Under the smoke: light on water, the ground a scout is looking at, rings round people who wait. */
export function lowLayers(scene: Scene, time: number, now: number, full: boolean): Layer[] {
  const { palette, place } = scene;
  const rays = scene.scouts.flatMap(({ id, colour }) => {
    const cell = scene.whereIs(id, now);
    if (!cell) return [];
    const sweep = LOOK_CELLS * Math.sin(2.6 * time);
    const [x, y] = cell;
    return [
      { from: place([x - LOOK_CELLS, y + sweep], 1.5), to: place([x + LOOK_CELLS, y + sweep], 1.5), colour, wide: 3 },
    ];
  });
  const layers: Layer[] = [
    new LineLayer({
      id: "sweep",
      data: rays,
      getSourcePosition: (d) => d.from,
      getTargetPosition: (d) => d.to,
      getColor: (d) => [...rgb(d.colour), 230],
      getWidth: (d) => d.wide,
      parameters: ON_TOP,
    }),
    new ScatterplotLayer<Cell>({
      id: "waiting",
      data: scene.waiting,
      getPosition: (c) => place(c, 0.9),
      getRadius: 11 + 26 * ((time / 2.2) % 1),
      getFillColor: [0, 0, 0, 0],
      getLineColor: [...rgb(palette.safety), 210 * (1 - ((time / 2.2) % 1))],
      stroked: true,
      lineWidthUnits: "pixels",
      getLineWidth: 2,
      updateTriggers: { getRadius: time, getLineColor: time },
      parameters: ON_TOP,
    }),
  ];
  if (full && scene.water.length > 0) {
    const step = Math.max(1, Math.floor(scene.water.length / GLINTS));
    const glints = scene.water.filter((_, i) => i % step === 0);
    layers.unshift(
      new LineLayer<Cell>({
        id: "glints",
        data: glints,
        getSourcePosition: ([x, y]) => place([x - 0.45 + 0.3 * Math.sin(0.5 * time + x), y], 0.5),
        getTargetPosition: ([x, y]) => place([x + 0.25 + 0.3 * Math.sin(0.5 * time + x), y], 0.5),
        getColor: ([x, y]) => [255, 255, 255, 120 * Math.max(0, Math.sin(1.1 * time + 6.3 * scatter(x, y, 4)))],
        getWidth: 1.5,
        updateTriggers: { getSourcePosition: time, getTargetPosition: time, getColor: time },
        parameters: SEE_THROUGH,
      }),
    );
  }
  return layers;
}

/** Over the city: routes that flow, radio, wind, and what has just happened. */
export function highLayers(scene: Scene, moments: Moment[], time: number, full: boolean): Layer[] {
  const { palette, place, wind, grid } = scene;
  const dots = [
    ...pulses(scene.routes, time).map((d) => ({ ...d, size: 3.2 })),
    ...pulses(scene.chosen, time).map((d) => ({ ...d, size: 3.8 })),
  ];
  const layers: Layer[] = [
    new ScatterplotLayer({
      id: "flow",
      data: dots,
      getPosition: (d) => place(d.cell, d.height),
      getRadius: (d) => d.size,
      radiusUnits: "pixels",
      getFillColor: (d) => rgb(d.colour),
      stroked: true,
      lineWidthUnits: "pixels",
      getLineWidth: 1.5,
      getLineColor: rgb(palette.outline),
      billboard: true,
      parameters: ON_TOP,
    }),
    new ScatterplotLayer({
      id: "packets",
      data: scene.links,
      getPosition: ({ from, to }, { index }) => {
        const share = (time / LINK_S + index * 0.37) % 1;
        return [0, 1, 2].map((i) => (from[i] ?? 0) + share * ((to[i] ?? 0) - (from[i] ?? 0))) as Point3;
      },
      getRadius: 2.4,
      radiusUnits: "pixels",
      getFillColor: rgb(palette.link),
      billboard: true,
      updateTriggers: { getPosition: time },
      parameters: SEE_THROUGH,
    }),
  ];
  if (full && wind.mps > 0.2) {
    const angle = (wind.deg * Math.PI) / 180;
    const [east, south] = [-Math.sin(angle), Math.cos(angle)]; // The way it blows, on a grid whose y runs south
    const pace = 0.35 * wind.mps; // Cells a second, faster than life so that it can be seen
    const long = 0.3 + 0.32 * wind.mps;
    const streaks = Array.from({ length: STREAKS }, (_, i) => {
      const life = (time / STREAK_S + scatter(i, 1, 1)) % 1;
      const round = Math.floor(time / STREAK_S + scatter(i, 1, 1));
      const [x, y] = [scatter(i, round, 2) * grid[0], scatter(i, round, 3) * grid[1]];
      const gone = pace * STREAK_S * (life - 0.5);
      return { x: x + east * gone, y: y + south * gone, strength: Math.sin(Math.PI * life) };
    });
    layers.push(
      new LineLayer({
        id: "wind",
        data: streaks,
        getSourcePosition: (d) => place([d.x - east * long, d.y - south * long], WIND_M),
        getTargetPosition: (d) => place([d.x, d.y], WIND_M),
        getColor: (d) => [...rgb(palette.ink3), 130 * d.strength],
        getWidth: 1.3,
        parameters: SEE_THROUGH,
      }),
    );
  }
  const rings = moments.flatMap(({ kind, cell, born }) => {
    const age = time - born;
    if (kind === "quake") {
      return [0, 0.45, 0.9, 1.35].flatMap((late) => {
        const share = (age - late) / 3.4;
        return share <= 0 || share >= 1
          ? []
          : [{ cell, radius: 380 * share, alpha: 230 * (1 - share) ** 1.5, px: 5 - 3 * share, colour: palette.safety }];
      });
    }
    const [since, colour] =
      kind === "dropped"
        ? [age - FALL_S, palette.fact]
        : kind === "aided"
          ? [age, palette.fact]
          : [age, kind === "found" ? palette.attention : palette.safety];
    return [0, 0.35].flatMap((late) => {
      const share = (since - late) / 1.4;
      return share <= 0 || share >= 1
        ? []
        : [{ cell, radius: 12 + 62 * share, alpha: 255 * (1 - share), px: 4 - 2 * share, colour }];
    });
  });
  const falling = moments.filter((m) => m.kind === "dropped" && time - m.born < FALL_S + 0.5);
  const drop = (m: Moment) => DROP_M * (1 - Math.min(1, (time - m.born) / FALL_S) ** 2) + 3;
  layers.push(
    new ScatterplotLayer({
      id: "moments",
      data: rings,
      getPosition: (d) => place(d.cell, 1),
      getRadius: (d) => d.radius,
      getFillColor: [0, 0, 0, 0],
      getLineColor: (d) => [...rgb(d.colour), d.alpha],
      getLineWidth: (d) => d.px,
      stroked: true,
      lineWidthUnits: "pixels",
      parameters: ON_TOP,
    }),
    new SimpleMeshLayer<Moment>({
      id: "parcels",
      data: falling,
      mesh: BOX,
      sizeScale: 1.6,
      getPosition: (m) => place(m.cell, drop(m)),
      getColor: rgb(palette.fact),
      updateTriggers: { getPosition: time },
    }),
  );
  return layers;
}
