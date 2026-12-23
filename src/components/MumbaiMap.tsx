import { useEffect, useMemo, useRef, useState } from "react";
import * as maplibregl from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import "maplibre-gl/dist/maplibre-gl.css";
import { Protocol } from "pmtiles";
import { MapLibreOverlay } from "@deck.gl/maplibre";
import { AmbientLight, DirectionalLight, type Layer, LightingEffect } from "@deck.gl/core";
import {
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
import type { Cell, Grid, MapProps } from "../types";
import type { ZoneMeta } from "../utils/coordinates";
import { agentName } from "../lib/format";
import { damage, placeBuildings, transformerFor, useFootprints, useZones } from "../lib/zone";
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
} from "../map/palette";
import { useLight } from "../lib/theme";
import { type Puff, flames, scatter, smokePuffs, softSpot } from "../map/air";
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
const FRAME_MS = 50; // Moving smoke and rotors do not need more than this
const SLOW_MS = 90; // A computer that takes longer than this for a picture gets a still one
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
  const lonLat = (x: number, y: number): Point2 => zone.gridToLonLat(x, y);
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

interface MumbaiMapProps extends MapProps {
  camera: Camera;
  follow: boolean;
  tour?: boolean; // Turns slowly round the area until somebody touches the map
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
  } = props;
  const light = useLight(); // The callers give the map a new key when this changes
  const palette = paletteOf(light);
  const box = useRef<HTMLDivElement | null>(null);
  const map = useRef<maplibregl.Map | null>(null);
  const overlay = useRef<MapLibreOverlay | null>(null);
  const [ready, setReady] = useState(false);
  const spot = useMemo(softSpot, []);
  const still = useRef<Layer[]>([]);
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
        ...viewFor(latest.current.camera, box.current),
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
  }, [zone]);

  useEffect(() => {
    if (!box.current) return;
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
    if (x !== undefined && y !== undefined) {
      map.current?.easeTo({ center: centre([x, y]), duration: latest.current.glideMs });
    }
  }, [followedKey, centre]);
  useEffect(() => {
    if (map.current) map.current.getCanvas().style.cursor = picking ? "crosshair" : "";
  }, [picking, ready]);

  const ground = useMemo<Layer[]>(() => {
    const mapped = buildings.length > 0;
    const covered = new Set(buildings.flatMap((b) => b.cells.map((c) => c.join())));
    const cells = frame.terrain.flatMap((row, y) => row.map((kind, x) => ({ kind, x, y })));
    // On a mapped area the streets come from the map below. The practice grid has none, so its cells are drawn.
    const streets = mapped ? [] : cells.filter((c) => c.kind === "road");
    const heap = cells
      .filter((c) => c.kind === "rubble" && !covered.has(`${c.x},${c.y}`))
      .flatMap(({ x, y }) =>
        [0, 1, 2, 3].map((n) => {
          const [a, b, c] = [scatter(x, y, n), scatter(x, y, n + 5), scatter(x, y, n + 9)];
          const [left, top, size] = [x + 0.62 * a, y + 0.62 * b, 0.25 + 0.3 * c];
          return {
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
    const blocks = mapped
      ? buildings.map((b, i) => {
          const lost = damage(b, frame.terrain);
          const height = lost * RUBBLE_M + (1 - lost) * b.height_m;
          return {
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
          .map((c) => ({ polygon: square(c.x, c.y), height: BUILDING_M, colour: mix(...palette.standing, 0.3) }));
    const roofs = blocks.map((b) => ({
      path: [...b.polygon, b.polygon[0] ?? [0, 0]].map((p): Point3 => [p[0], p[1], b.height + 0.4]),
      fallen: b.height < 6,
    }));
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
      new SolidPolygonLayer({
        id: "blocks",
        data: [...blocks, ...heap],
        getPolygon: (c) => c.polygon,
        getFillColor: (c) => c.colour,
        getElevation: (c) => c.height,
        extruded: true,
        material: MATTE,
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
  }, [frame.terrain, buildings, square, bands, lonLat, cols, rows, palette]);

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
    const turns = new Map(
      agents.map((m) => [m.id, heading(trails[m.id], frame.agents[m.id]?.route.slice(0, 2) ?? [])]),
    );
    const moving = { getPosition: glideMs };
    const names = (id: string, data: Mark[], transitions: Record<string, number>) =>
      new TextLayer<Mark>({
        id,
        data,
        getText: (m) =>
          m.agent ? `${agentName(m.agent)}${m.label.replace(/^\S+/, "")}` : m.id === "base" ? "Base" : m.label,
        getPosition: (m) =>
          m.agent
            ? place(m, height(m) + 14)
            : m.id === "base"
              ? raised(m.cell, 0)
              : raised(m.cell, m.symbol === "confirmed" ? 64 : 40),
        // Agents parked side by side take turns to stand higher, so that no label covers the next.
        getPixelOffset: (m) => (m.id === "base" ? [0, 26] : [0, m.nudge > 0 && m.nudge % 2 === 0 ? -40 : -14]),
        getColor: (m) =>
          m.agent && m.labelColour === palette.ink
            ? rgb(m.colour)
            : m.agent
              ? rgb(m.labelColour)
              : m.id === "base"
                ? rgb(palette.ink3)
                : rgb(palette.onSignal),
        getSize: 13,
        fontFamily: "IBM Plex Sans",
        fontWeight: 600,
        background: true,
        getBackgroundColor: (m) =>
          m.agent || m.id === "base" ? [...rgb(palette.labelBack), 225] : [...rgb(m.colour), 240],
        backgroundPadding: [6, 3],
        transitions,
        parameters: ON_TOP,
      });
    const shown: Layer[] = [...ground];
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
        radius: 1.6,
        diskResolution: 8,
        getElevation: (m) => (m.symbol === "confirmed" ? 62 : 38),
        getFillColor: (m) => [...rgb(m.colour), 210],
        material: false,
        parameters: ON_TOP,
      }),
      new LineLayer<Mark>({
        id: "tethers",
        data: agents.filter((m) => height(m) > RIDE_M),
        getSourcePosition: (m) => place(m, 0),
        getTargetPosition: (m) => place(m),
        getColor: (m) => [...rgb(m.colour), 120],
        getWidth: 1,
        transitions: { getSourcePosition: glideMs, getTargetPosition: glideMs },
        parameters: SEE_THROUGH,
      }),
      new SimpleMeshLayer<Mark>({
        id: "look",
        data: looking,
        mesh: LOOK,
        getPosition: (m) => place(m, height(m) - 2),
        getScale: (m) => [VIEW_M, VIEW_M, height(m) - 2],
        getColor: (m) => [...rgb(m.colour), 44],
        material: false,
        transitions: moving,
        parameters: SEE_THROUGH,
      }),
      ...(Object.keys(MESHES) as Body[]).map(
        (body) =>
          new SimpleMeshLayer<Mark>({
            id: `agents-${body}`,
            data: agents.filter((m) => bodyOf(m.symbol) === body),
            mesh: MESHES[body],
            sizeScale: MODEL_SCALE,
            getPosition: (m) => place(m, height(m) + (isFlyer(m.symbol) && flies(m) ? 0 : 1)),
            getOrientation: (m) => [0, turns.get(m.id) ?? 0, m.colour === palette.safety ? 24 : 0],
            getColor: (m) => rgb(m.colour),
            material: { ambient: 0.75, diffuse: 0.6, shininess: 30, specularColor: [90, 90, 90] },
            pickable: true,
            transitions: moving,
          }),
      ),
      ...(Object.keys(DISCS) as (keyof typeof DISCS)[]).map(
        (body) =>
          new SimpleMeshLayer<Mark>({
            id: `rotors-${body}`,
            data: agents.filter((m) => m.symbol === body && flies(m)),
            mesh: DISCS[body],
            sizeScale: MODEL_SCALE,
            getPosition: (m) => place(m),
            getOrientation: (m) => [0, turns.get(m.id) ?? 0, 0],
            getColor: [...rgb(palette.ink), 60],
            material: false,
            transitions: moving,
            parameters: SEE_THROUGH,
          }),
      ),
      // A label glides from the one with the same place in the list. Survivors come and go, so theirs stand still.
      names("labels-people", people, {}),
      names("labels", [...(base ? [base] : []), ...agents], moving),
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
    overlay.current.setProps({ layers: shown });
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
  ]);

  // Smoke, fire and the slow turn move between messages. Everything else waits for the planner.
  useEffect(() => {
    if (!ready || camera === "city") return;
    const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let [turning, slow, last, frameId] = [tour && !calm, 0, performance.now(), 0];
    const stop = () => {
      turning = false;
    };
    const touched = ["mousedown", "wheel", "touchstart"] as const;
    const target = map.current;
    touched.forEach((kind) => target?.on(kind, stop));
    const puffs = (id: string, data: Puff[], fiery: boolean, time: number) =>
      new IconLayer<Puff>({
        id,
        data,
        iconAtlas: spot,
        iconMapping: SPOT,
        getIcon: () => "spot",
        getPosition: (p) =>
          raised(
            [
              p.cell[0] - 0.5 + 0.35 * Math.sin(0.5 * time + p.phase),
              p.cell[1] - 0.5 + 0.35 * Math.cos(0.4 * time + p.phase),
            ],
            p.height + (fiery ? 0 : 2.5 * Math.sin(0.6 * time + 2 * p.phase)),
          ),
        getSize: (p) => p.size,
        sizeUnits: "meters",
        getColor: (p) => p.colour,
        updateTriggers: { getPosition: time },
        parameters: fiery && !light ? AS_LIGHT : SEE_THROUGH,
      });
    const draw = (time: number) => {
      if (!overlay.current) return;
      const air: Layer[] = [];
      if (fire && burning > 0.05) {
        const flicker = 0.85 + 0.15 * Math.sin(9 * time) * Math.sin(5.3 * time);
        air.push(
          new ScatterplotLayer({
            id: "firelight",
            data: [92, 80, 69, 58, 48, 38, 29, 21, 13],
            getPosition: () => raised(fire, 0.9),
            getRadius: (r: number) => r * (0.6 + 0.4 * burning),
            getFillColor: [255, 120, 40, 24 * flicker],
            updateTriggers: { getFillColor: flicker },
            parameters: light ? SEE_THROUGH : AS_LIGHT,
          }),
          puffs("flames", flames(fire, burning, time), true, time),
        );
      }
      if (latest.current.layers.smoke) air.push(puffs("smoke", smoke, false, time));
      const at = still.current.findIndex((l) => l.id === "rings");
      overlay.current.setProps({ layers: [...still.current.slice(0, at), ...air, ...still.current.slice(at)] });
    };
    draw(last / 1000);
    if (calm) return;
    const tick = (now: number) => {
      const gap = now - last;
      if (gap >= FRAME_MS) {
        slow = gap > SLOW_MS ? slow + 1 : Math.max(0, slow - 1);
        if (slow > 12) return; // The mission matters more than the smoke
        last = now;
        draw(now / 1000);
        if (turning && target && !target.isMoving()) target.setBearing(target.getBearing() + (TURN_DEG_S * gap) / 1000);
      }
      frameId = requestAnimationFrame(tick);
    };
    frameId = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(frameId);
      touched.forEach((kind) => target?.off(kind, stop));
    };
    // `still` is a ref, but its new layers must be drawn together with the smoke
  }, [
    ready,
    camera,
    tour,
    light,
    fire,
    burning,
    smoke,
    spot,
    raised,
    layers.smoke,
    frame,
    preview,
    draft,
    focus,
    selected,
    ground,
  ]);

  return (
    <div
      ref={box}
      className="h-full w-full bg-ground"
      role="application"
      aria-label="3D map of the mission area. The agent table and the log hold the same information as text."
    />
  );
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
