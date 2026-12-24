import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import * as maplibregl from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import "maplibre-gl/dist/maplibre-gl.css";
import { Protocol } from "pmtiles";
import { MapLibreOverlay } from "@deck.gl/maplibre";
import { AmbientLight, DirectionalLight, type Layer, LightingEffect, WebMercatorViewport } from "@deck.gl/core";
import {
  BitmapLayer,
  ColumnLayer,
  IconLayer,
  LineLayer,
  PathLayer,
  ScatterplotLayer,
  SolidPolygonLayer,
  TextLayer,
} from "@deck.gl/layers";
import { SimpleMeshLayer } from "@deck.gl/mesh-layers";
import { contours } from "d3-contour";
import type { Cell, Detection, Frame, Grid, MapProps } from "../types";
import type { ZoneMeta } from "../utils/coordinates";
import { agentName } from "../lib/format";
import { damage, placeBuildings, transformerFor, useFootprints, useZones } from "../lib/zone";
import { type Tag, lifts } from "../map/labels";
import { type Mark, agentMarks, cross, searchPeak, routes, survivorMarks } from "../map/marks";
import { MUMBAI_ORIENTATION_PLACES, createMumbaiMapStyle } from "../map/mapStyle";
import {
  BELIEF_FLOOR,
  SMOKE_CLOSED,
  SMOKE_EDGE,
  type Rgb,
  agentColour,
  mix,
  rgb,
  paletteOf,
  type Palette,
  isNight,
} from "../map/palette";
import { SPARE, shadePicture } from "../map/shade";
import { type Moment, type Scene, alive, highLayers, lowLayers, newMoments, track } from "../map/motion";
import { useLight } from "../lib/theme";
import { CityStill } from "./Headline";
import { type Puff, flames, scatter, smokePuffs, softSpot, tongue } from "../map/air";
import { MODELS, ROTORS, VIEW, isFlyer, meshOf } from "../map/models";
import type { Symbol } from "../map/symbols";

export type Camera = "plan" | "oblique" | "city";

type Point2 = [number, number];
type Point3 = [number, number, number];

const CELL_M = 10;
const BAND_M = 26; // Drawn height between altitude bands
const RIDE_M = 5; // Drones hover this much above their band, so a parked one stands on its legs
const BUILDING_M = 12; // Drawn height on the practice grid. Real zones use the mapped or estimated height.
const RUBBLE_M = 3;
const TOP_PX = 44;
const MODEL_SCALE = 1.9;
const PAD_M = 42; // Between agents that share a cell
const VIEW_M = 50; // Width of a scout's look, as in the roster
const FLY_MS = 1100;
const TURN_DEG_S = 1.6;
/** Milliseconds for each picture. A computer that cannot keep up moves to the next, and at the end stands still. */
const PACES = [16, 33, 50, 100] as const;
const AIR_MS = 30; // Smoke, wind and light are drawn half as often as the agents, and nobody can tell
const PROOF = 600; // Pictures in time before a slower map tries the faster pace again
const TRIES = 3;
const PATIENCE = 24; // Late pictures before the pace drops
const RISE_MS = 1100;
const STILL_ZONE = "vile_parle_west"; // The area in the still picture
const OPENING_MS = 3200;
const CHASE = { zoom: 1.15, pitch: 66 };
const HOME_VIEW: Record<Camera, { zoom: number; pitch: number; bearing: number }> = {
  oblique: { zoom: 16.3, pitch: 56, bearing: -28 },
  plan: { zoom: 15.9, pitch: 0, bearing: 0 },
  city: { zoom: 10.6, pitch: 0, bearing: 0 },
};
const ROOM = { width: 1000, height: 640 }; // The size of map that HOME_VIEW was set for
const ON_TOP = { depthCompare: "always", depthWriteEnabled: false } as const;
const SEE_THROUGH = { depthWriteEnabled: false } as const;
const AS_LIGHT = {
  depthWriteEnabled: false,
  blend: true,
  blendColorSrcFactor: "src-alpha",
  blendColorDstFactor: "one",
  blendAlphaSrcFactor: "zero",
  blendAlphaDstFactor: "one",
} as const;
const BUILT: Record<string, string> = { rubble: "r", building: "b" };
const MATTE = { ambient: 0.5, diffuse: 0.75, shininess: 8, specularColor: [44, 46, 50] as Rgb };

const MESHES = {
  scout: meshOf(MODELS.scout),
  cargo: meshOf(MODELS.cargo),
  relay: meshOf(MODELS.relay),
  rover: meshOf(MODELS.rover),
};
const DISCS = { scout: meshOf(ROTORS.scout), cargo: meshOf(ROTORS.cargo), relay: meshOf(ROTORS.relay) };
const LOOK = meshOf(VIEW);
type Body = keyof typeof MESHES;
const bodyOf = (symbol: Symbol): Body => (symbol in MESHES ? (symbol as Body) : "rover");

/** One neutral sun from the north-west, and a little light from the other side. */
const lighting = (day: boolean) =>
  new LightingEffect({
    sky: new AmbientLight({ color: [255, 255, 255], intensity: day ? 0.95 : 0.85 }),
    sun: new DirectionalLight({ color: [255, 250, 242], intensity: day ? 0.95 : 1.3, direction: [1.4, 1, -1.5] }),
    bounce: new DirectionalLight({ color: [225, 235, 250], intensity: day ? 0.25 : 0.4, direction: [-1, -0.6, -0.6] }),
  });

maplibregl.setWorkerUrl(workerUrl);
maplibregl.addProtocol("pmtiles", new Protocol().tile);

/** The camera for a map of this size: a wide window comes closer, a narrow one steps back. */
function viewFor(camera: Camera, box: HTMLElement) {
  const home = HOME_VIEW[camera];
  const fit = Math.min(box.clientWidth / ROOM.width, box.clientHeight / ROOM.height);
  return camera === "city" ? home : { ...home, zoom: home.zoom + Math.log2(Math.max(0.4, fit)) };
}

/** Degrees that a model turns about the vertical to point the way the agent last moved. */
function heading(trail: Cell[] | undefined, route: Cell[]): number {
  const now = trail?.at(-1);
  const before = trail?.filter((c) => now && (c[0] !== now[0] || c[1] !== now[1])).at(-1);
  const [from, to] = before ? [before, now] : [now ?? route[0], route[1]];
  if (!from || !to) return 0;
  return (Math.atan2(-(to[0] - from[0]), -(to[1] - from[1])) * 180) / Math.PI;
}

/** Conversions from grid cells to positions on the map, for one zone. */
function geometry(middle: Point2) {
  const zone = transformerFor(middle);
  // Over an area this small the map projection is a plane to within a few centimetres, and a plane is quick.
  const [origin, right, down] = [zone.gridToLonLat(0, 0), zone.gridToLonLat(50, 0), zone.gridToLonLat(0, 50)];
  const lonLat = (x: number, y: number): Point2 => [
    origin[0] + (x * (right[0] - origin[0]) + y * (down[0] - origin[0])) / 50,
    origin[1] + (x * (right[1] - origin[1]) + y * (down[1] - origin[1])) / 50,
  ];
  const centre = ([x, y]: Cell): Point2 => lonLat(x + 0.5, y + 0.5);
  const bands = (grid: Grid, levels: number[]): { level: number; rings: Point2[][] }[] =>
    contours()
      .size([grid[0]?.length ?? 0, grid.length])
      .thresholds(levels)(grid.flat())
      .flatMap((shape) =>
        shape.coordinates.map((polygon) => ({
          level: shape.value,
          rings: polygon.map((ring) => ring.map(([x = 0, y = 0]) => lonLat(x, y))),
        })),
      );
  return {
    zone,
    lonLat,
    centre,
    bands,
    raised: (cell: Cell, height: number): Point3 => [...centre(cell), height],
    metresEast: ([x, y]: Cell, metres: number, height: number): Point3 => [
      ...lonLat(x + 0.5 + metres / CELL_M, y + 0.5),
      height,
    ],
    square: (x: number, y: number): Point2[] => [
      lonLat(x, y),
      lonLat(x + 1, y),
      lonLat(x + 1, y + 1),
      lonLat(x, y + 1),
    ],
    outlines: (grid: Grid, level: number) =>
      bands(grid, [level]).flatMap((band) => band.rings.map((path) => ({ path }))),
  };
}

const SPOT = { spot: { x: 0, y: 0, width: 128, height: 128, mask: true } };

/** Terrain of one kind as a grid of 0 and 1, softened, so that its outline is a shoreline and not a staircase. */
function softened(terrain: string[][], kind: string): Grid {
  const is = (x: number, y: number) => {
    const row = terrain[Math.max(0, Math.min(terrain.length - 1, y))];
    return row?.[Math.max(0, Math.min(row.length - 1, x))] === kind ? 1 : 0;
  };
  return terrain.map((row, y) =>
    row.map(
      (_, x) =>
        (4 * is(x, y) +
          2 * (is(x - 1, y) + is(x + 1, y) + is(x, y - 1) + is(x, y + 1)) +
          is(x - 1, y - 1) +
          is(x + 1, y - 1) +
          is(x - 1, y + 1) +
          is(x + 1, y + 1)) /
        16,
    ),
  );
}

/** A building, a cell of one, or a stone of a heap. */
interface Block {
  key: string;
  polygon: Point2[];
  height: number;
  colour: Rgb;
}

/** Where an agent is drawn, and the way it points. */
interface Pose {
  at: Point3;
  turn: number;
}
/** The way from the place in one message to the place in the next. */
interface Flight {
  from: Pose;
  to: Pose;
  since: number;
  ms: number;
}
function poseAt({ from, to, since, ms }: Flight, now: number): Pose {
  const share = ms === 0 ? 1 : Math.min(1, Math.max(0, (now - since) / ms));
  if (share === 1) return to;
  const between = (a: number, b: number) => a + share * (b - a);
  const turn = ((((to.turn - from.turn) % 360) + 540) % 360) - 180; // The short way round
  return {
    at: [between(from.at[0], to.at[0]), between(from.at[1], to.at[1]), between(from.at[2], to.at[2])],
    turn: from.turn + share * turn,
  };
}

const LABEL_PX = 13;
const LABEL_FONT = `600 ${LABEL_PX}px "IBM Plex Sans"`;
const REARRANGE_MS = 250;

const nameOf = (m: Mark) =>
  m.agent ? `${agentName(m.agent)}${m.label.replace(/^\S+/, "")}` : m.id === "base" ? "Base" : m.label;

const pen = document.createElement("canvas").getContext("2d");
const widths = new Map<string, number>();
function widthOf(text: string): number {
  const known = widths.get(text);
  if (known !== undefined || !pen) return known ?? 8 * text.length;
  pen.font = LABEL_FONT;
  const width = pen.measureText(text).width + 12;
  widths.set(text, width);
  return width;
}

/** The labels as they would lie on the screen now, each with its scale: a label further away is smaller. */
function tagsOn(map: maplibregl.Map, labels: { id: string; text: string; at: Point3; down: number }[]) {
  const canvas = map.getCanvas();
  const { lng, lat } = map.getCenter();
  const view = new WebMercatorViewport({
    width: canvas.clientWidth,
    height: canvas.clientHeight,
    longitude: lng,
    latitude: lat,
    zoom: map.getZoom(),
    pitch: map.getPitch(),
    bearing: map.getBearing(),
    padding: { top: TOP_PX, bottom: 0, left: 0, right: 0 },
  });
  const depth = ([x = 0, y = 0, z = 0]: number[]) => {
    const m = view.viewProjectionMatrix as number[];
    return (m[3] ?? 0) * x + (m[7] ?? 0) * y + (m[11] ?? 0) * z + (m[15] ?? 1);
  };
  return labels.flatMap(({ id, text, at, down }): (Tag & { scale: number })[] => {
    const far = depth(view.projectPosition(at));
    if (far <= 0) return []; // Behind the camera
    const scale = view.focalDistance / far;
    const [x = 0, y = 0] = view.project(at);
    return [{ id, x, y: y + scale * down, width: scale * widthOf(text), height: scale * (LABEL_PX + 7), scale }];
  });
}

const settle = (t: number) => 1 - (1 - t) ** 3;

/** Where the camera is before it flies to its place. */
function openingFor(home: ReturnType<typeof viewFor>, camera: Camera, tour: boolean, calm: boolean) {
  if (calm || camera === "city") return home;
  return tour
    ? { zoom: home.zoom - 1.5, pitch: 18, bearing: home.bearing - 80 }
    : { zoom: home.zoom - 0.35, pitch: Math.max(0, home.pitch - 10), bearing: home.bearing };
}

/** Lit windows on the walls of standing blocks. Which ones are lit is decoration, and always the same. */
function windowsOf(blocks: { ring: Cell[]; height: number }[], raised: (cell: Cell, height: number) => Point3) {
  return blocks.flatMap(({ ring, height }, b) => {
    if (height < 6) return [];
    const count = Math.min(26, 4 + Math.floor(height / 1.5));
    return Array.from({ length: count }, (_, i): Point3 => {
      const side = Math.floor(scatter(b, i, 1) * ring.length);
      const from: Cell = ring[side] ?? [0, 0];
      const to: Cell = ring[(side + 1) % ring.length] ?? from;
      const share = 0.1 + 0.8 * scatter(b, i, 2);
      const floor = 1.5 + 3 * Math.floor((scatter(b, i, 3) * (height - 2)) / 3);
      // `raised` gives the middle of a cell, so half a cell is taken off
      return raised([from[0] + share * (to[0] - from[0]) - 0.5, from[1] + share * (to[1] - from[1]) - 0.5], floor);
    });
  });
}

interface MumbaiMapProps extends MapProps {
  camera: Camera;
  follow: boolean;
  tour?: boolean; // The first screen: the camera flies in
  orbit?: boolean; // Turns slowly round the area until somebody touches the map
  onFailure: (reason: string) => void;
}

/** The mission area in 3D, placed on the offline map of Mumbai. Give it a new key for a new zone. */
export function MumbaiMap(props: MumbaiMapProps) {
  const {
    frame,
    scenario,
    layers,
    selected,
    trails,
    preview,
    draft,
    focus,
    picking,
    glideMs,
    camera,
    follow,
    tour = false,
    orbit = tour,
    events,
  } = props;
  const night = isNight(scenario.family);
  const light = useLight() && !night; // The callers give the map a new key when this changes
  const palette = paletteOf(light, night);
  const [calm] = useState(() => window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  const box = useRef<HTMLDivElement | null>(null);
  const map = useRef<maplibregl.Map | null>(null);
  const overlay = useRef<MapLibreOverlay | null>(null);
  const [ready, setReady] = useState(false);
  const spot = useMemo(softSpot, []);
  const flame = useMemo(tongue, []);
  const still = useRef<Layer[]>([]);
  const flights = useRef(new Map<string, Flight>());
  const movers = useRef<(now: number) => Layer[]>(() => []);
  const zones = useZones();
  const [{ zone, lonLat, centre, raised, metresEast, square, bands, outlines }] = useState(() =>
    geometry(scenario.zone_centre),
  );
  const footprints = useFootprints(scenario.zone, scenario.zone_mapped);
  const [cols, rows] = scenario.grid_size;
  const buildings = useMemo(() => placeBuildings(footprints, [cols, rows]), [footprints, cols, rows]);
  const latest = useRef({ ...props, palette, light });
  useEffect(() => {
    latest.current = { ...props, palette, light };
  });

  useEffect(() => {
    if (!box.current) return;
    let created: maplibregl.Map;
    try {
      created = new maplibregl.Map({
        container: box.current,
        style: createMumbaiMapStyle(zone.getBoundaryPolygonLonLat(), latest.current.palette),
        center: latest.current.scenario.zone_centre,
        ...openingFor(viewFor(latest.current.camera, box.current), latest.current.camera, tour, calm),
        maxPitch: 72,
        canvasContextAttributes: { antialias: true },
        attributionControl: false,
      });
    } catch (error) {
      latest.current.onFailure(error instanceof Error ? error.message : String(error));
      return;
    }
    created.setPadding({ top: TOP_PX, bottom: 0, left: 0, right: 0 }); // The view buttons lie over the top edge
    map.current = created;
    created.getCanvas().addEventListener("webglcontextlost", () => {
      // Closing the map also drops its context, and that is not a failure.
      if (map.current === created) latest.current.onFailure("The graphics card reset");
    });
    const cellAt = (at: maplibregl.LngLat): Cell | null => {
      const [x, y] = zone.lonLatToGrid(at.lng, at.lat).map(Math.floor) as Cell;
      const [cols, rows] = latest.current.scenario.grid_size;
      return x >= 0 && y >= 0 && x < cols && y < rows ? [x, y] : null;
    };
    created.on("load", () => {
      // The label font must be in memory before deck.gl draws its letters.
      void document.fonts.load('500 12px "IBM Plex Mono"').then(() => {
        if (map.current !== created) return;
        overlay.current = new MapLibreOverlay({
          interleaved: true,
          layers: [],
          effects: [lighting(latest.current.light)],
        });
        created.addControl(overlay.current);
        setReady(true);
        const at = latest.current.camera;
        if (!calm && at !== "city" && box.current) {
          created.easeTo({ ...viewFor(at, box.current), duration: tour ? OPENING_MS : FLY_MS, easing: settle });
        }
      });
    });
    created.on("click", (e) => {
      const cell = cellAt(e.lngLat);
      const hit = latest.current.picking
        ? null
        : overlay.current?.pickObject({
            x: e.point.x,
            y: e.point.y,
            radius: 10,
            layerIds: ["agents-scout", "agents-cargo", "agents-relay", "agents-rover"],
          });
      const mark = hit?.object as Mark | undefined;
      if (mark?.agent) latest.current.onAgent(mark.agent);
      else if (cell) latest.current.onCell(cell);
    });
    created.on("mousemove", (e) => latest.current.onHover(cellAt(e.lngLat)));
    created.on("mouseout", () => latest.current.onHover(null));
    return () => {
      map.current = null;
      overlay.current = null;
      created.remove();
    };
  }, [zone, tour, calm]);

  const opened = useRef(false);
  useEffect(() => {
    if (!box.current) return;
    if (!opened.current) {
      opened.current = true; // The map starts in this view by itself
      return;
    }
    map.current?.flyTo({
      center: camera === "city" ? [72.87, 19.02] : latest.current.scenario.zone_centre,
      ...viewFor(camera, box.current),
      duration: latest.current.glideMs === 0 ? 0 : FLY_MS,
    });
  }, [camera]);
  useEffect(() => {
    if (focus) map.current?.easeTo({ center: centre(focus), duration: latest.current.glideMs === 0 ? 0 : FLY_MS });
  }, [focus, centre]);
  const followed = follow && selected ? frame.agents[selected]?.pos : undefined;
  const followedKey = followed?.join();
  useEffect(() => {
    const [x, y] = followedKey?.split(",").map(Number) ?? [];
    const { camera, selected, frame, trails, glideMs } = latest.current;
    if (x === undefined || y === undefined || !map.current || !box.current) return;
    // The camera flies behind the agent and turns a part of the way at each step, so that a corner is a curve.
    const now = map.current.getBearing();
    const ahead = -heading(trails[selected ?? ""], frame.agents[selected ?? ""]?.route.slice(0, 2) ?? []);
    const turn = ((((ahead - now) % 360) + 540) % 360) - 180;
    map.current.easeTo({
      center: centre([x, y]),
      zoom: viewFor(camera, box.current).zoom + CHASE.zoom,
      ...(camera === "plan" ? {} : { pitch: CHASE.pitch, bearing: now + 0.3 * turn }),
      duration: glideMs === 0 ? FLY_MS : Math.max(glideMs, 250),
      easing: (t) => t,
    });
  }, [followedKey, centre]);
  const chasing = followedKey !== undefined;
  const chased = useRef(false);
  useEffect(() => {
    if (chased.current && !chasing && box.current) {
      const { camera, scenario } = latest.current;
      map.current?.easeTo({ center: scenario.zone_centre, ...viewFor(camera, box.current), duration: FLY_MS });
    }
    chased.current = chasing;
  }, [chasing]);
  useEffect(() => {
    if (map.current) map.current.getCanvas().style.cursor = picking ? "crosshair" : "";
  }, [picking, ready]);

  const ground = useMemo<Layer[]>(() => {
    const mapped = buildings.length > 0;
    // On a mapped area the streets come from the map below. The practice grid has none, so its cells are drawn.
    const streets = mapped
      ? []
      : frame.terrain.flatMap((row, y) => row.flatMap((kind, x) => (kind === "road" ? [{ x, y }] : [])));
    const water = bands(softened(frame.terrain, "water"), [0.45]);
    return [
      new SolidPolygonLayer({
        id: "floor",
        data: [{ polygon: [lonLat(0, 0), lonLat(cols, 0), lonLat(cols, rows), lonLat(0, rows)] }],
        getPolygon: (d) => d.polygon,
        getFillColor: [...rgb(palette.terrain.open ?? palette.ground), mapped ? 90 : 255],
        extruded: false,
        parameters: SEE_THROUGH,
      }),
      new SolidPolygonLayer({
        id: "streets",
        data: streets,
        getPolygon: (c) => square(c.x, c.y),
        getFillColor: rgb(palette.terrain.road ?? palette.ink3),
        extruded: false,
        parameters: SEE_THROUGH,
      }),
      new SolidPolygonLayer({
        id: "water",
        data: water,
        getPolygon: (d) => d.rings,
        getFillColor: [...rgb(palette.water), 220],
        extruded: false,
        parameters: SEE_THROUGH,
      }),
      new PathLayer({
        id: "shore",
        data: water.flatMap((d) => d.rings.map((path) => ({ path }))),
        getPath: (d) => d.path,
        getColor: [...rgb(palette.shore), 190],
        getWidth: 1.5,
        widthUnits: "pixels",
        parameters: SEE_THROUGH,
      }),
    ];
  }, [frame.terrain, buildings, square, bands, lonLat, cols, rows, palette]);

  // The blocks change only when something falls. Rising water must not build them again.
  const standing = frame.terrain.map((row) => row.map((kind) => BUILT[kind] ?? " ").join("")).join("");
  const terrain = useMemo(
    () => frame.terrain,
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the text says all that the blocks depend on
    [standing],
  );
  const city = useMemo<Layer[]>(() => {
    const mapped = buildings.length > 0;
    const covered = new Set(buildings.flatMap((b) => b.cells.map((c) => c.join())));
    const cells = terrain.flatMap((row, y) => row.map((kind, x) => ({ kind, x, y })));
    const heap = cells
      .filter((c) => c.kind === "rubble" && !covered.has(`${c.x},${c.y}`))
      .flatMap(({ x, y }) =>
        [0, 1, 2, 3].map((n): Block => {
          const [a, b, c] = [scatter(x, y, n), scatter(x, y, n + 5), scatter(x, y, n + 9)];
          const [left, top, size] = [x + 0.62 * a, y + 0.62 * b, 0.25 + 0.3 * c];
          return {
            key: `${x},${y},${n}`,
            polygon: [
              lonLat(left, top + 0.2 * size),
              lonLat(left + size, top),
              lonLat(left + 0.9 * size, top + size),
              lonLat(left + 0.1 * size, top + 0.8 * size),
            ],
            height: 0.8 + 3.4 * b,
            colour: mix(...palette.fallen, c),
          };
        }),
      );
    const blocks: Block[] = mapped
      ? buildings.map((b, i) => {
          const lost = damage(b, terrain);
          const height = lost * RUBBLE_M + (1 - lost) * b.height_m;
          return {
            key: String(i),
            polygon: b.lonlat,
            height,
            colour:
              lost > 0
                ? mix(...palette.fallen, 0.8 * scatter(i, 0, 0))
                : mix(...palette.standing, Math.min(1, b.height_m / 45)),
          };
        })
      : cells
          .filter((c) => c.kind === "building")
          .map((c) => ({
            key: `${c.x},${c.y}`,
            polygon: square(c.x, c.y),
            height: BUILDING_M,
            colour: mix(...palette.standing, 0.3),
          }));
    const cast = mapped
      ? buildings.map((b, i) => ({ ring: b.coords, height: blocks[i]?.height ?? 0 }))
      : cells
          .filter((c) => c.kind === "building")
          .map(({ x, y }) => ({
            ring: [
              [x, y],
              [x + 1, y],
              [x + 1, y + 1],
              [x, y + 1],
            ] as Cell[],
            height: BUILDING_M,
          }));
    const lit = palette.windows === null ? [] : windowsOf(cast, raised);
    const roofs = blocks.map((b) => ({
      path: [...b.polygon, b.polygon[0] ?? [0, 0]].map((p): Point3 => [p[0], p[1], b.height + 0.4]),
      fallen: b.height < 6,
    }));
    return [
      new BitmapLayer({
        id: "shades",
        image: shadePicture(cast, [cols, rows], palette.cast),
        bounds: [
          [...lonLat(-SPARE, rows + SPARE), 0],
          [...lonLat(-SPARE, -SPARE), 0],
          [...lonLat(cols + SPARE, -SPARE), 0],
          [...lonLat(cols + SPARE, rows + SPARE), 0],
        ],
        parameters: SEE_THROUGH,
      }),
      new SolidPolygonLayer<Block>({
        id: "blocks",
        data: [...blocks, ...heap],
        getPolygon: (c) => c.polygon,
        getFillColor: (c) => c.colour,
        getElevation: (c) => c.height,
        extruded: true,
        material: MATTE,
      }),
      new ScatterplotLayer<Point3>({
        id: "windows",
        data: lit,
        getPosition: (p) => p,
        getRadius: 1.2,
        radiusMinPixels: 1.1,
        radiusMaxPixels: 3,
        getFillColor: [...(palette.windows ?? rgb(palette.ink)), 215],
        billboard: true,
        parameters: SEE_THROUGH,
      }),
      new PathLayer({
        id: "roofs",
        data: roofs,
        getPath: (d) => d.path,
        getColor: (d) => [...rgb(palette.roof), d.fallen ? 60 : 105],
        getWidth: 1,
        widthUnits: "pixels",
        parameters: SEE_THROUGH,
      }),
    ];
  }, [terrain, buildings, square, lonLat, raised, cols, rows, palette]);

  const redraw = useRef<(() => void) | null>(null);
  // Labels move apart when they would cover each other, also while the camera moves.
  const labelled = useRef<{ id: string; text: string; at: Point3; down: number }[]>([]);
  const raisedBy = useRef(new Map<string, number>());
  const shownUp = useRef(new Map<string, number>());
  const arranged = useRef(0);
  const arrange = useCallback(() => {
    if (!map.current) return;
    const tags = tagsOn(map.current, labelled.current);
    const up = lifts(tags);
    raisedBy.current = new Map(
      tags.map(({ id, scale }) => {
        const px = (up.get(id) ?? 0) / scale;
        const old = raisedBy.current.get(id);
        return [id, old !== undefined && Math.abs(px - old) < 3 ? old : px];
      }),
    );
  }, []);
  // A label slides to its new height.
  const slide = useCallback(() => {
    let moved = false;
    const next = new Map<string, number>();
    for (const [id, px] of raisedBy.current) {
      const old = shownUp.current.get(id);
      const step = old === undefined || calm ? px : Math.abs(px - old) < 1 ? px : old + 0.3 * (px - old);
      moved ||= step !== old;
      next.set(id, step);
    }
    if (!moved) return;
    shownUp.current = next;
    arranged.current += 1;
  }, [calm]);
  useEffect(() => {
    const target = map.current;
    if (!ready || !target || camera === "city") return;
    const settled = () => {
      arrange();
      redraw.current?.();
    };
    target.on("moveend", settled);
    return () => void target.off("moveend", settled);
  }, [ready, camera, arrange]);

  // Blocks rise when the area opens, and sink when the agents report that one has fallen.
  const growth = useRef({ since: 0, from: new Map<string, number>(), now: new Map<string, number>(), done: true });
  const grow = useCallback(
    (layers: Layer[], now: number): Layer[] => {
      const g = growth.current;
      if (g.done) return layers;
      const share = calm ? 1 : Math.min(1, Math.max(0, (now - g.since) / RISE_MS));
      g.done = share === 1;
      const height = (b: Block) => {
        const from = g.from.get(b.key) ?? 0;
        return from + settle(share) * (b.height - from);
      };
      return layers.map((layer) => {
        if (layer.id !== "blocks") return layer;
        (layer.props.data as Block[]).forEach((b) => g.now.set(b.key, height(b)));
        return (layer as SolidPolygonLayer<Block>).clone({
          getElevation: height,
          updateTriggers: { getElevation: share },
        });
      });
    },
    [calm],
  );
  useEffect(() => {
    if (buildings.length === 0 && scenario.zone_mapped) return; // The outlines are still on their way
    growth.current = { since: performance.now(), from: new Map(growth.current.now), now: new Map(), done: false };
  }, [city, buildings, scenario.zone_mapped]);

  const belief = useMemo(() => {
    const high = searchPeak(frame.belief_heatmap);
    return bands(
      frame.belief_heatmap,
      [0.2, 0.45, 0.7].map((share) => share * high),
    );
  }, [frame.belief_heatmap, bands]);
  const beliefTop = Math.max(...belief.map((b) => b.level), BELIEF_FLOOR);
  const smokeEdge = useMemo(() => outlines(frame.plume, SMOKE_CLOSED), [frame.plume, outlines]);
  const smokeThin = useMemo(() => outlines(frame.plume, SMOKE_EDGE), [frame.plume, outlines]);
  const smokeAhead = useMemo(() => outlines(frame.plume_forecast, SMOKE_CLOSED), [frame.plume_forecast, outlines]);
  const { fire } = scenario;
  const smoke = useMemo(() => smokePuffs(frame.plume, fire, palette.smoke), [frame.plume, fire, palette]);
  const burning = useMemo(() => {
    if (!fire) return 0;
    const near = frame.plume
      .slice(Math.max(0, fire[1] - 2), fire[1] + 3)
      .map((row) => row.slice(Math.max(0, fire[0] - 2), fire[0] + 3));
    return Math.min(1, Math.max(0, ...near.flat()));
  }, [frame.plume, fire]);

  useEffect(() => {
    if (!ready || !overlay.current) return;
    if (camera === "city") {
      still.current = cityLayers(zones, scenario.zone, palette);
      overlay.current.setProps({ layers: still.current });
      return;
    }
    const line = <T,>(
      id: string,
      data: T[],
      path: (d: T) => Point2[] | Point3[],
      colour: (d: T) => string,
      px = 2,
      alpha = 255,
      parameters: typeof ON_TOP | typeof SEE_THROUGH = ON_TOP,
    ) =>
      new PathLayer<T>({
        id,
        data,
        getPath: path,
        getColor: (d) => [...rgb(colour(d)), alpha],
        getWidth: px,
        widthUnits: "pixels",
        capRounded: true,
        jointRounded: true,
        parameters,
      });
    const [base, ...agents] = agentMarks(frame, scenario, selected, palette);
    const people = survivorMarks(frame, palette);
    const flies = (m: Mark) => isFlyer(m.symbol) && m.colour !== palette.safety;
    const height = (m: Mark) => (flies(m) ? m.band * BAND_M + RIDE_M : 0);
    const place = (m: Mark, up = height(m)): Point3 => metresEast(m.cell, m.nudge * PAD_M, up);
    const markOf = new Map(agents.map((m) => [m.id, m]));
    const ends = (id: string): Point3 | null => {
      const mark = markOf.get(id);
      return id === "base" ? raised(scenario.base, 8) : mark ? place(mark) : null;
    };
    const edges = frame.radio_edges.flatMap(([a, b]) => {
      const [from, to] = [ends(a), ends(b)];
      return from && to ? [{ from, to }] : [];
    });
    const altitude = (id: string) => {
      const mark = markOf.get(id);
      return mark ? Math.max(1.5, height(mark)) : 1.5;
    };
    const started = performance.now();
    flights.current = new Map(
      agents.map((m) => {
        const to: Pose = { at: place(m), turn: heading(trails[m.id], frame.agents[m.id]?.route.slice(0, 2) ?? []) };
        const old = flights.current.get(m.id);
        if (old && old.to.at.every((v, i) => v === to.at[i]) && old.to.turn === to.turn) return [m.id, old];
        return [m.id, { from: old ? poseAt(old, started) : to, to, since: started, ms: glideMs }];
      }),
    );
    const labelAt = (m: Mark): Point3 =>
      m.agent
        ? place(m, height(m) + 14)
        : m.id === "base"
          ? raised(m.cell, 0)
          : raised(m.cell, m.symbol === "confirmed" ? 64 : 40);
    const labelDown = (m: Mark) => (m.id === "base" ? 26 : -14);
    labelled.current = [...(base ? [base] : []), ...agents, ...people].map((m) => ({
      id: m.id,
      text: nameOf(m),
      at: labelAt(m),
      down: labelDown(m),
    }));
    arrange();
    const names = (id: string, data: Mark[], at: (m: Mark) => Point3, moment: number) =>
      new TextLayer<Mark>({
        id,
        data,
        getText: nameOf,
        getPosition: at,
        getPixelOffset: (m) => [0, labelDown(m) - (shownUp.current.get(m.id) ?? 0)],
        getColor: (m) =>
          m.agent && m.labelColour === palette.ink
            ? rgb(m.colour)
            : m.agent
              ? rgb(m.labelColour)
              : m.id === "base"
                ? rgb(palette.ink3)
                : rgb(palette.onSignal),
        getSize: LABEL_PX,
        fontFamily: "IBM Plex Sans",
        fontWeight: 600,
        background: true,
        getBackgroundColor: (m) =>
          m.agent || m.id === "base" ? [...rgb(palette.labelBack), 225] : [...rgb(m.colour), 240],
        backgroundPadding: [6, 3],
        updateTriggers: { getPosition: moment, getPixelOffset: arranged.current },
        parameters: ON_TOP,
      });
    const bodies = new Map(
      (Object.keys(MESHES) as Body[]).map((body) => [body, agents.filter((m) => bodyOf(m.symbol) === body)]),
    );
    const spinning = new Map(
      (Object.keys(DISCS) as Body[]).map((body) => [body, agents.filter((m) => m.symbol === body && flies(m))]),
    );
    const shown: Layer[] = [...ground, ...city];
    if (layers.belief) {
      shown.push(
        new SolidPolygonLayer({
          id: "belief",
          data: belief,
          getPolygon: (d) => d.rings,
          getFillColor: [...rgb(palette.attention), 30],
          parameters: SEE_THROUGH,
        }),
        new PathLayer({
          id: "belief-edge",
          data: belief.flatMap(({ level, rings }) => rings.map((path) => ({ level, path }))),
          getPath: (d) => d.path,
          getColor: (d) => [...rgb(palette.attention), 40 + 150 * (d.level / beliefTop)],
          getWidth: 1.5,
          widthUnits: "pixels",
          parameters: SEE_THROUGH,
        }),
      );
    }
    const loop = (inset: number) => [
      lonLat(-inset, -inset),
      lonLat(cols + inset, -inset),
      lonLat(cols + inset, rows + inset),
      lonLat(-inset, rows + inset),
      lonLat(-inset, -inset),
    ];
    shown.push(
      line(
        "edge",
        [{ path: loop(0.4) }],
        (d) => d.path,
        () => palette.frame,
        2,
        200,
        SEE_THROUGH,
      ),
      line(
        "no-fly",
        frame.no_fly.map(([x, y]) => ({ path: [lonLat(x, y + 1), lonLat(x + 1, y)] })),
        (d) => d.path,
        () => palette.safety,
        1.5,
      ),
    );
    if (layers.smoke) {
      shown.push(
        line(
          "smoke-thin",
          smokeThin,
          (d) => d.path,
          () => palette.safety,
          1,
          110,
          SEE_THROUGH,
        ),
        line(
          "smoke-closed",
          smokeEdge,
          (d) => d.path,
          () => palette.safety,
          2.5,
        ),
      );
    }
    if (layers.forecast)
      shown.push(
        line(
          "smoke-ahead",
          smokeAhead,
          (d) => d.path,
          () => palette.accent,
          1.5,
          170,
        ),
      );
    if (base) {
      shown.push(
        new ScatterplotLayer<Mark>({
          id: "pad",
          data: [base],
          getPosition: (m) => raised(m.cell, 0.6),
          getRadius: 17,
          getFillColor: [...rgb(palette.ground), 230],
          getLineColor: rgb(palette.ink),
          stroked: true,
          getLineWidth: 1.6,
          parameters: SEE_THROUGH,
        }),
      );
    }
    shown.push(
      new LineLayer({
        id: "trails",
        data: Object.entries(trails).flatMap(([id, t]) =>
          t.slice(1).map((to, i) => ({ id, from: t[i] ?? to, to, age: (i + 1) / t.length })),
        ),
        getSourcePosition: (d) => raised(d.from, altitude(d.id)),
        getTargetPosition: (d) => raised(d.to, altitude(d.id)),
        getColor: (d) => [...rgb(agentColour(palette, d.id)), 230 * d.age ** 1.5],
        getWidth: (d) => 1 + 4 * d.age,
        parameters: SEE_THROUGH,
      }),
    );
    if (layers.radio) {
      shown.push(
        new LineLayer({
          id: "radio",
          data: edges,
          getSourcePosition: (d) => d.from,
          getTargetPosition: (d) => d.to,
          getColor: [...rgb(palette.link), 150],
          getWidth: 1.2,
          parameters: SEE_THROUGH,
        }),
      );
    }
    if (layers.routes && preview === null) {
      const old = Object.values(frame.agents).filter((a) => a.ghost_route.length > 1);
      shown.push(
        line(
          "old-routes",
          old,
          (a) => a.ghost_route.map((c) => raised(c, altitude(a.id))),
          (a) => agentColour(palette, a.id),
          1,
          70,
        ),
        line(
          "routes-shade",
          routes({ frame, selected }),
          (r) => r.path.map((c) => raised(c, altitude(r.id))),
          () => palette.outline,
          5,
          130,
        ),
        line(
          "routes",
          routes({ frame, selected }),
          (r) => r.path.map((c) => raised(c, altitude(r.id))),
          (r) => agentColour(palette, r.id),
          2.5,
          235,
        ),
      );
    }
    const looking = agents.filter(
      (m) => m.symbol === "scout" && m.band > 0 && flies(m) && frame.agents[m.id]?.status === "executing",
    );
    shown.push(
      line(
        "preview-shade",
        (preview?.routes ?? []).map((path) => ({ path })),
        (d) => d.path.map((c) => raised(c, 6)),
        () => palette.outline,
        8,
        150,
      ),
      line(
        "preview",
        (preview?.routes ?? []).map((path) => ({ path })),
        (d) => d.path.map((c) => raised(c, 6)),
        () => palette.accent,
        4,
      ),
      line(
        "losses",
        (preview?.losses ?? []).flatMap(({ cell }) => cross(cell).map((path) => ({ path }))),
        (d) => d.path.map((c) => raised(c, 8)),
        () => palette.safety,
        5,
      ),
      line(
        "draft",
        draft.length > 0 ? [{ path: [...draft, draft[0] ?? [0, 0]] }] : [],
        (d) => d.path.map(centre),
        () => palette.safety,
        3,
      ),
      new ScatterplotLayer<Mark>({
        id: "rings",
        data: people,
        getPosition: (m) => raised(m.cell, 0.8),
        getRadius: 11,
        getFillColor: (m) => [...rgb(m.colour), 70],
        getLineColor: (m) => rgb(m.colour),
        stroked: true,
        lineWidthUnits: "pixels",
        getLineWidth: 2.5,
        parameters: ON_TOP,
      }),
      new ColumnLayer<Mark>({
        id: "beacons",
        data: people,
        getPosition: (m) => raised(m.cell, 0),
        radius: 1.1,
        diskResolution: 8,
        getElevation: (m) => (m.symbol === "confirmed" ? 62 : 38),
        getFillColor: (m) => [...rgb(m.colour), 210],
        material: false,
        parameters: ON_TOP,
      }),
    );
    if (focus) {
      const [x, y] = focus;
      const ring = [
        lonLat(x - 1, y - 1),
        lonLat(x + 2, y - 1),
        lonLat(x + 2, y + 2),
        lonLat(x - 1, y + 2),
        lonLat(x - 1, y - 1),
      ];
      shown.push(
        line(
          "focus",
          [{ path: ring }],
          (d) => d.path,
          () => palette.accent,
          3,
        ),
      );
    }
    still.current = shown;
    const flying = agents.filter((m) => height(m) > RIDE_M);
    const named = [...(base ? [base] : []), ...agents];
    movers.current = (now) => {
      // Where every agent is in this picture. While all stand still the moment stays, and nothing is sent again.
      const ends = [...flights.current.values()].map((f) => f.since + f.ms);
      const moment = Math.min(now, Math.max(0, ...ends));
      const poses = new Map([...flights.current].map(([id, flight]) => [id, poseAt(flight, moment)]));
      const at = (m: Mark, up = 0): Point3 => {
        const [x, y, z] = poses.get(m.id)?.at ?? place(m);
        return [x, y, z + up];
      };
      const foot = (m: Mark): Point3 => [at(m)[0], at(m)[1], 0];
      const orientation = (m: Mark): Point3 => [
        0,
        poses.get(m.id)?.turn ?? 0,
        m.colour === palette.safety && isFlyer(m.symbol) ? 24 : 0,
      ];
      const placed = { getPosition: moment, getOrientation: moment };
      return [
        new LineLayer<Mark>({
          id: "tethers",
          data: flying,
          getSourcePosition: foot,
          getTargetPosition: (m) => at(m),
          getColor: (m) => [...rgb(m.colour), 120],
          getWidth: 1,
          updateTriggers: { getSourcePosition: moment, getTargetPosition: moment },
          parameters: SEE_THROUGH,
        }),
        new SimpleMeshLayer<Mark>({
          id: "look",
          data: looking,
          mesh: LOOK,
          getPosition: (m) => at(m, -2),
          getScale: (m) => [VIEW_M, VIEW_M, Math.max(1, at(m)[2] - 2)],
          getColor: (m) => (night ? [255, 240, 205, 70] : [...rgb(m.colour), 44]),
          material: false,
          updateTriggers: { getPosition: moment, getScale: moment },
          parameters: SEE_THROUGH,
        }),
        ...(Object.keys(MESHES) as Body[]).flatMap((body) => {
          const data = bodies.get(body) ?? [];
          return data.length === 0
            ? []
            : [
                new SimpleMeshLayer<Mark>({
                  id: `agents-${body}`,
                  data,
                  mesh: MESHES[body],
                  sizeScale: MODEL_SCALE,
                  getPosition: (m) => at(m, flies(m) ? 0 : 1),
                  getOrientation: orientation,
                  getColor: (m) => rgb(m.colour),
                  material: { ambient: 0.75, diffuse: 0.6, shininess: 30, specularColor: [90, 90, 90] },
                  pickable: true,
                  updateTriggers: placed,
                }),
              ];
        }),
        ...(Object.keys(DISCS) as (keyof typeof DISCS)[]).flatMap((body) => {
          const data = spinning.get(body) ?? [];
          return data.length === 0
            ? []
            : [
                new SimpleMeshLayer<Mark>({
                  id: `rotors-${body}`,
                  data,
                  mesh: DISCS[body],
                  sizeScale: MODEL_SCALE,
                  getPosition: (m) => at(m),
                  getOrientation: orientation,
                  getColor: [...rgb(palette.ink), 60],
                  material: false,
                  updateTriggers: placed,
                  parameters: SEE_THROUGH,
                }),
              ];
        }),
        names("labels-people", people, labelAt, 0),
        names("labels", named, (m) => (m.agent ? at(m, 14) : labelAt(m)), moment),
      ];
    };
    if (!redraw.current) overlay.current.setProps({ layers: [...shown, ...movers.current(Infinity)] });
  }, [
    ready,
    camera,
    zones,
    frame,
    scenario,
    layers,
    selected,
    trails,
    preview,
    draft,
    focus,
    glideMs,
    ground,
    city,
    belief,
    beliefTop,
    smokeEdge,
    smokeThin,
    smokeAhead,
    cols,
    rows,
    centre,
    lonLat,
    raised,
    metresEast,
    palette,
    night,
    calm,
    arrange,
  ]);

  // Agents glide between two messages, and what hangs on them has to glide along.
  const glide = useRef<{ from: Record<string, Cell>; to: Record<string, Cell>; since: number; ms: number }>({
    from: {},
    to: {},
    since: 0,
    ms: 0,
  });
  const whereIs = useCallback((id: string, now: number): Cell | null => {
    const { from, to, since, ms } = glide.current;
    const [a, b] = [from[id], to[id]];
    if (!a || !b) return b ?? null;
    const share = ms === 0 ? 1 : Math.min(1, (now - since) / ms);
    return [a[0] + share * (b[0] - a[0]), a[1] + share * (b[1] - a[1])];
  }, []);
  const before = useRef<Frame | null>(null);
  const moments = useRef<Moment[]>([]);
  useEffect(() => {
    const now = performance.now();
    const to = Object.fromEntries(Object.values(frame.agents).map((a) => [a.id, a.pos]));
    const from = Object.fromEntries(
      Object.keys(to).map((id) => [id, whereIs(id, now) ?? to[id] ?? [0, 0]] as [string, Cell]),
    );
    glide.current = { from, to, since: now, ms: glideMs };
    const flown = ({ cell }: Detection) => {
      const near = Object.values(frame.agents)
        .filter((a) => /cargo/.test(a.id))
        .some((a) => Math.hypot(a.pos[0] - cell[0], a.pos[1] - cell[1]) < 4);
      return near;
    };
    const fresh = glideMs === 0 ? [] : newMoments(before.current, frame, events ?? [], flown, now / 1000);
    moments.current = [...alive(moments.current, now / 1000), ...fresh];
    before.current = frame;
  }, [frame, events, glideMs, whereIs]);

  const waterCells = useMemo(
    () => frame.terrain.flatMap((row, y) => row.flatMap((kind, x): Cell[] => (kind === "water" ? [[x, y]] : []))),
    [frame.terrain],
  );
  const scene = useMemo<Scene>(() => {
    const flying = (id: string) => {
      const agent = frame.agents[id];
      return agent && isFlyer(scenario.roster.find((r) => r.agent_id === id)?.symbol ?? "rover")
        ? agent.alt_band * BAND_M + RIDE_M
        : 1.5;
    };
    const ends = (id: string): Point3 | null => {
      const agent = frame.agents[id];
      return id === "base" ? raised(scenario.base, 8) : agent ? raised(agent.pos, flying(id)) : null;
    };
    return {
      palette,
      place: raised,
      grid: [cols, rows],
      routes:
        layers.routes && preview === null
          ? routes({ frame, selected }).map((r) => track(r.path, flying(r.id), agentColour(palette, r.id)))
          : [],
      chosen: (preview?.routes ?? []).filter((r) => r.length > 1).map((r) => track(r, 6, palette.accent)),
      links: layers.radio
        ? frame.radio_edges.flatMap(([a, b]) => {
            const [from, to] = [ends(a), ends(b)];
            return from && to ? [{ from, to }] : [];
          })
        : [],
      waiting: frame.detections.filter((d) => d.status === "confirmed").map((d) => d.cell),
      scouts: Object.values(frame.agents)
        .filter((a) => a.status === "executing" && a.alt_band > 0 && /scout/.test(a.id))
        .map((a) => ({ id: a.id, colour: agentColour(palette, a.id) })),
      whereIs,
      wind: frame.wind,
      water: waterCells,
    };
  }, [
    frame,
    scenario,
    palette,
    raised,
    cols,
    rows,
    layers.routes,
    layers.radio,
    preview,
    selected,
    waterCells,
    whereIs,
  ]);

  // Everything that moves is drawn here. One loop runs for as long as the map is open, and reads what is current.
  const air = { scene, fire, burning, smoke, smoky: layers.smoke, light, spot, flame, raised };
  const moving = useRef(air);
  const pace = useRef(0);
  useEffect(() => {
    moving.current = air;
    redraw.current?.(); // New layers of the mission are drawn together with what moves
  });
  useEffect(() => {
    if (!ready || camera === "city") return;
    let [late, last, tidied, frameId] = [0, performance.now(), 0, 0];
    let [seen, inTime, tries] = [performance.now(), 0, 0];
    let air: { low: Layer[]; high: Layer[]; drawn: number } = { low: [], high: [], drawn: -Infinity };
    const inTheAir = (now: number) => {
      const time = now / 1000;
      const { scene, fire, burning, smoke, smoky, light, spot, flame, raised } = moving.current;
      const full = !calm && pace.current < 3;
      const low: Layer[] = calm ? [] : lowLayers(scene, time, now, full);
      if (fire && burning > 0.05) {
        const flicker = 0.85 + 0.15 * Math.sin(9 * time) * Math.sin(5.3 * time);
        low.push(
          new ScatterplotLayer({
            id: "firelight",
            data: GLOW,
            getPosition: () => raised(fire, 0.9),
            getRadius: (r: number) => r * (0.6 + 0.4 * burning),
            getFillColor: [255, 120, 40, (light ? 8 : 24) * flicker],
            updateTriggers: { getFillColor: flicker },
            parameters: light ? SEE_THROUGH : AS_LIGHT,
          }),
          puffLayer("flames", flames(fire, burning, time), time, flame, raised, light ? SEE_THROUGH : AS_LIGHT),
        );
      }
      if (smoky) low.push(puffLayer("smoke", smoke, time, spot, raised, SEE_THROUGH));
      moments.current = alive(moments.current, time);
      air = { low, high: calm ? [] : highLayers(scene, moments.current, time, full), drawn: now };
    };
    const draw = (now: number, fresh: boolean) => {
      if (!overlay.current) return;
      const newAir = fresh || now - air.drawn >= AIR_MS;
      if (newAir) inTheAir(now);
      const moment = Math.max(0, ...[...flights.current.values()].map((f) => f.since + f.ms));
      if (!newAir && now > moment + 50) return; // Nothing has moved since the last picture
      const at = still.current.findIndex((l) => l.id === "rings");
      slide();
      still.current = grow(still.current, now);
      const jump = calm || PACES[pace.current] === undefined; // Nobody draws the way between two messages
      const agents = movers.current(jump ? Infinity : now);
      overlay.current.setProps({
        layers: [...still.current.slice(0, at), ...air.low, ...air.high, ...still.current.slice(at), ...agents],
      });
    };
    redraw.current = () => draw(performance.now(), true);
    redraw.current();
    if (calm) return;
    const tick = (now: number) => {
      const wanted = PACES[pace.current];
      if (wanted === undefined) return; // The mission matters more than the smoke
      inTime = now - seen < 21 ? inTime + 1 : Math.max(0, inTime - 20);
      seen = now;
      if (pace.current > 0 && inTime > PROOF && tries < TRIES) {
        [pace.current, inTime, tries] = [pace.current - 1, 0, tries + 1]; // It was slow for a while only
      }
      const gap = now - last;
      if (gap >= wanted - 4) {
        if (gap < 1000) late = gap > 1.7 * wanted ? late + 1 : Math.max(0, late - 1); // A hidden tab is not slow
        if (late > PATIENCE) [pace.current, late, inTime] = [pace.current + 1, 0, 0];
        last = now;
        if (now - tidied > REARRANGE_MS) {
          tidied = now;
          arrange();
        }
        draw(now, false);
      }
      frameId = requestAnimationFrame(tick);
    };
    frameId = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(frameId);
      redraw.current = null;
    };
  }, [ready, camera, calm, arrange, slide, grow]);

  useEffect(() => {
    const target = map.current;
    if (!ready || !target || !orbit || calm || camera === "city") return;
    let [last, frameId] = [performance.now(), 0];
    const turn = (now: number) => {
      const gap = Math.min(100, now - last);
      last = now;
      if (PACES[pace.current] === undefined) return;
      if (!target.isMoving()) target.setBearing(target.getBearing() + (TURN_DEG_S * gap) / 1000);
      frameId = requestAnimationFrame(turn);
    };
    frameId = requestAnimationFrame(turn);
    const stop = () => cancelAnimationFrame(frameId);
    const touched = ["mousedown", "wheel", "touchstart"] as const;
    touched.forEach((kind) => target.on(kind, stop));
    return () => {
      stop();
      touched.forEach((kind) => target.off(kind, stop));
    };
  }, [ready, orbit, calm, camera]);

  return (
    <div className="relative h-full w-full">
      <div
        ref={box}
        className="h-full w-full bg-ground"
        role="application"
        aria-label="3D map of the mission area. The agent table and the log hold the same information as text."
      />
      {tour && (
        // Nobody sees the empty map while the area loads
        <div
          className={`pointer-events-none absolute inset-0 bg-ground transition-opacity duration-500 ${ready ? "opacity-0" : ""}`}
        >
          {scenario.zone === STILL_ZONE && <CityStill light={light} />}
        </div>
      )}
    </div>
  );
}

const GLOW = [92, 80, 69, 58, 48, 38, 29, 21, 13]; // Radii in metres

function puffLayer(
  id: string,
  data: Puff[],
  time: number,
  spot: string,
  raised: (cell: Cell, height: number) => Point3,
  parameters: typeof SEE_THROUGH | typeof AS_LIGHT,
) {
  const drift = id === "smoke" ? 2.5 : 0;
  return new IconLayer<Puff>({
    id,
    data,
    iconAtlas: spot,
    iconMapping: SPOT,
    getIcon: () => "spot",
    getPosition: ({ cell, height, phase }) =>
      raised(
        [cell[0] - 0.5 + 0.35 * Math.sin(0.5 * time + phase), cell[1] - 0.5 + 0.35 * Math.cos(0.4 * time + phase)],
        height + drift * Math.sin(0.6 * time + 2 * phase),
      ),
    getSize: (p) => p.size,
    sizeUnits: "meters",
    getColor: (p) => p.colour,
    updateTriggers: { getPosition: time },
    parameters,
  });
}

/** The five districts a mission can run in, with the current one marked. */
function cityLayers(zones: ZoneMeta[], current: string, palette: Palette): Layer[] {
  return [
    new PathLayer<ZoneMeta>({
      id: "districts",
      data: zones,
      getPath: (z) => transformerFor(z.center).getBoundaryPolygonLonLat(),
      getColor: (z) => rgb(z.id === current ? palette.accent : palette.ink3),
      getWidth: 4,
      widthUnits: "pixels",
    }),
    new TextLayer({
      id: "places",
      data: MUMBAI_ORIENTATION_PLACES,
      getPosition: (d) => d.coordinates,
      getText: (d) => d.name,
      getSize: (d) => (d.importance === "primary" ? 14 : 12),
      getColor: (d) => rgb(d.importance === "primary" ? palette.ink : palette.ink3),
      getPixelOffset: [0, -14],
      fontFamily: "IBM Plex Sans",
    }),
  ];
}
