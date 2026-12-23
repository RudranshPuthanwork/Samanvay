import { useEffect, useMemo, useRef, useState } from "react";
import * as maplibregl from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import "maplibre-gl/dist/maplibre-gl.css";
import { Protocol } from "pmtiles";
import { MapLibreOverlay } from "@deck.gl/maplibre";
import type { Layer } from "@deck.gl/core";
import { IconLayer, LineLayer, PathLayer, SolidPolygonLayer, TextLayer } from "@deck.gl/layers";
import { contours } from "d3-contour";
import type { Cell, Grid, MapProps } from "../types";
import type { ZoneMeta } from "../utils/coordinates";
import { damage, placeBuildings, transformerFor, useFootprints, useZones } from "../lib/zone";
import { type Mark, agentMarks, cross, searchPeak, routes, survivorMarks } from "../map/marks";
import { MUMBAI_ORIENTATION_PLACES, createMumbaiMapStyle } from "../map/mapStyle";
import {
  ATTENTION,
  BELIEF_FLOOR,
  INK,
  INK_3,
  SAFETY,
  SMOKE_CLOSED,
  SMOKE_EDGE,
  TERRAIN,
  agentColour,
  rgb,
} from "../map/palette";
import { SYMBOLS, drawSymbol } from "../map/symbols";

export type Camera = "plan" | "oblique" | "city";

type Point2 = [number, number];
type Point3 = [number, number, number];

const BAND_M = 25; // Drawn height between altitude bands
const BUILDING_M = 12; // Drawn height on the practice grid. Real zones use the mapped or estimated height.
const RUBBLE_M = 2;
const RUBBLE_COLOUR = "#7D6B54";
const BUILDING_COLOUR = "#59636D";
const ICON = 64;
const PITCH = 44; // Pixels between agents that share a cell
const FLY_MS = 700;
const HOME_VIEW: Record<Camera, { zoom: number; pitch: number; bearing: number }> = {
  oblique: { zoom: 15.9, pitch: 48, bearing: -18 },
  plan: { zoom: 16.1, pitch: 0, bearing: 0 },
  city: { zoom: 10.3, pitch: 0, bearing: 0 },
};
const ON_TOP = { depthCompare: "always", depthWriteEnabled: false } as const;

maplibregl.setWorkerUrl(workerUrl);
maplibregl.addProtocol("pmtiles", new Protocol().tile);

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

function symbolAtlas(): string {
  const canvas = document.createElement("canvas");
  canvas.width = ICON * SYMBOLS.length;
  canvas.height = ICON;
  const ctx = canvas.getContext("2d");
  if (ctx) SYMBOLS.forEach((s, i) => drawSymbol(ctx, s, (i + 0.5) * ICON, ICON / 2, ICON * 0.42, INK, "transparent"));
  return canvas.toDataURL();
}
const ICONS = Object.fromEntries(
  SYMBOLS.map((s, i) => [s, { x: i * ICON, y: 0, width: ICON, height: ICON, mask: true }]),
);

interface MumbaiMapProps extends MapProps {
  camera: Camera;
  follow: boolean;
  onFailure: (reason: string) => void;
}

/** The mission area in 3D, placed on the offline map of Mumbai. Give it a new key for a new zone. */
export function MumbaiMap(props: MumbaiMapProps) {
  const { frame, scenario, layers, selected, trails, preview, draft, focus, picking, glideMs, camera, follow } = props;
  const box = useRef<HTMLDivElement | null>(null);
  const map = useRef<maplibregl.Map | null>(null);
  const overlay = useRef<MapLibreOverlay | null>(null);
  const [ready, setReady] = useState(false);
  const atlas = useMemo(symbolAtlas, []);
  const zones = useZones();
  const [{ zone, lonLat, centre, raised, square, bands, outlines }] = useState(() => geometry(scenario.zone_centre));
  const footprints = useFootprints(scenario.zone, scenario.zone_mapped);
  const [cols, rows] = scenario.grid_size;
  const buildings = useMemo(() => placeBuildings(footprints, [cols, rows]), [footprints, cols, rows]);
  const latest = useRef(props);
  useEffect(() => {
    latest.current = props;
  });

  useEffect(() => {
    if (!box.current) return;
    let created: maplibregl.Map;
    try {
      created = new maplibregl.Map({
        container: box.current,
        style: createMumbaiMapStyle(zone.getBoundaryPolygonLonLat()),
        center: latest.current.scenario.zone_centre,
        ...HOME_VIEW[latest.current.camera],
        maxPitch: 65,
        attributionControl: false,
      });
    } catch (error) {
      latest.current.onFailure(error instanceof Error ? error.message : String(error));
      return;
    }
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
        overlay.current = new MapLibreOverlay({ interleaved: true, layers: [] });
        created.addControl(overlay.current);
        setReady(true);
      });
    });
    created.on("click", (e) => {
      const cell = cellAt(e.lngLat);
      const hit = latest.current.picking
        ? null
        : overlay.current?.pickObject({ x: e.point.x, y: e.point.y, radius: 10, layerIds: ["agents"] });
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
    map.current?.flyTo({
      center: camera === "city" ? [72.87, 19.02] : latest.current.scenario.zone_centre,
      ...HOME_VIEW[camera],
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
    const cells = frame.terrain.flatMap((row, y) =>
      row.map((kind, x) => ({ kind, key: `${x},${y}`, polygon: square(x, y) })),
    );
    // Real buildings fall cell by cell. Loose rubble, and every block of the practice grid, is a plain cell.
    const covered = new Set(buildings.flatMap((b) => b.cells.map((c) => c.join())));
    const plain = cells
      .filter((c) => c.kind === "rubble" || (c.kind === "building" && buildings.length === 0))
      .filter((c) => !covered.has(c.key))
      .map((c) => ({
        polygon: c.polygon,
        height: c.kind === "rubble" ? RUBBLE_M : BUILDING_M,
        colour: c.kind === "rubble" ? RUBBLE_COLOUR : BUILDING_COLOUR,
      }));
    const standing = buildings.map((b) => {
      const lost = damage(b, frame.terrain);
      return {
        polygon: b.lonlat,
        height: lost * RUBBLE_M + (1 - lost) * b.height_m,
        colour: lost > 0 ? RUBBLE_COLOUR : BUILDING_COLOUR,
      };
    });
    return [
      new SolidPolygonLayer({
        id: "ground",
        data: cells,
        getPolygon: (c) => c.polygon,
        getFillColor: (c) => rgb(TERRAIN[c.kind] ?? "#1B2025"),
        extruded: false,
      }),
      new SolidPolygonLayer({
        id: "blocks",
        data: [...plain, ...standing],
        getPolygon: (c) => c.polygon,
        getFillColor: (c) => rgb(c.colour),
        getElevation: (c) => c.height,
        extruded: true,
        material: { ambient: 0.55, diffuse: 0.5, shininess: 1, specularColor: [0, 0, 0] },
      }),
    ];
  }, [frame.terrain, buildings, square]);

  const belief = useMemo(() => {
    const high = searchPeak(frame.belief_heatmap);
    return bands(
      frame.belief_heatmap,
      [0.15, 0.35, 0.55, 0.75].map((share) => share * high),
    );
  }, [frame.belief_heatmap, bands]);
  const beliefTop = Math.max(...belief.map((b) => b.level), BELIEF_FLOOR);
  const smoke = useMemo(() => bands(frame.plume, [0.1, SMOKE_EDGE, 0.35, SMOKE_CLOSED, 0.7]), [frame.plume, bands]);
  const smokeEdge = useMemo(() => outlines(frame.plume, SMOKE_CLOSED), [frame.plume, outlines]);
  const smokeAhead = useMemo(() => outlines(frame.plume_forecast, SMOKE_CLOSED), [frame.plume_forecast, outlines]);

  useEffect(() => {
    if (!ready || !overlay.current) return;
    if (camera === "city") {
      overlay.current.setProps({ layers: cityLayers(zones, scenario.zone) });
      return;
    }
    const line = <T,>(
      id: string,
      data: T[],
      path: (d: T) => Point2[] | Point3[],
      colour: (d: T) => string,
      px = 2,
      alpha = 255,
    ) =>
      new PathLayer<T>({
        id,
        data,
        getPath: path,
        getColor: (d) => [...rgb(colour(d)), alpha],
        getWidth: px,
        widthUnits: "pixels",
        parameters: ON_TOP,
      });
    const agents = agentMarks(frame, scenario, selected);
    const height = (m: Mark) => m.band * BAND_M;
    const marks = [...survivorMarks(frame), ...agents];
    const hatch = frame.no_fly.map(([x, y]) => ({ path: [lonLat(x, y + 1), lonLat(x + 1, y)] }));
    const heightOf = (id: string) => BAND_M * (frame.agents[id]?.alt_band ?? 0);
    const edges = frame.radio_edges.flatMap(([a, b]) => {
      const ends = [a, b].map((id) => (id === "base" ? scenario.base : frame.agents[id]?.pos));
      return ends[0] && ends[1] ? [{ from: raised(ends[0], heightOf(a)), to: raised(ends[1], heightOf(b)) }] : [];
    });
    const shown: Layer[] = [...ground];
    if (layers.belief) {
      // Lines, not a tint: shaded buildings would look like rubble.
      shown.push(
        new PathLayer({
          id: "belief",
          data: belief.flatMap(({ level, rings }) => rings.map((path) => ({ level, path }))),
          getPath: (d) => d.path,
          getColor: (d) => [...rgb(ATTENTION), 70 + 185 * (d.level / beliefTop)],
          getWidth: 1,
          widthUnits: "pixels",
          parameters: ON_TOP,
        }),
      );
    }
    if (layers.smoke) {
      shown.push(
        new SolidPolygonLayer({
          id: "smoke",
          data: smoke,
          getPolygon: (d) => d.rings,
          getFillColor: [...rgb(SAFETY), 38],
          parameters: ON_TOP,
        }),
        line(
          "smoke-closed",
          smokeEdge,
          (d) => d.path,
          () => SAFETY,
          1.5,
        ),
      );
    }
    if (layers.forecast)
      shown.push(
        line(
          "smoke-ahead",
          smokeAhead,
          (d) => d.path,
          () => SAFETY,
          1,
          150,
        ),
      );
    shown.push(
      line(
        "edge",
        [{ path: [lonLat(0, 0), lonLat(cols, 0), lonLat(cols, rows), lonLat(0, rows), lonLat(0, 0)] }],
        (d) => d.path,
        () => INK_3,
        1,
      ),
      line(
        "no-fly",
        hatch,
        (d) => d.path,
        () => SAFETY,
        1,
      ),
      line(
        "trails",
        Object.entries(trails),
        ([, t]) => t.map(centre),
        ([id]) => agentColour(id),
        1,
        110,
      ),
    );
    if (layers.radio) {
      shown.push(
        new LineLayer({
          id: "radio",
          data: edges,
          getSourcePosition: (d) => d.from,
          getTargetPosition: (d) => d.to,
          getColor: rgb(INK_3),
          getWidth: 1,
          parameters: ON_TOP,
        }),
      );
    }
    if (layers.routes && preview === null) {
      const old = Object.values(frame.agents).filter((a) => a.ghost_route.length > 1);
      shown.push(
        line(
          "old-routes",
          old,
          (a) => a.ghost_route.map(centre),
          (a) => agentColour(a.id),
          1,
          80,
        ),
        line(
          "routes",
          routes({ frame, selected }),
          (r) => r.path.map(centre),
          (r) => agentColour(r.id),
          2,
        ),
      );
    }
    shown.push(
      line(
        "preview",
        (preview?.routes ?? []).map((path) => ({ path })),
        (d) => d.path.map(centre),
        () => ATTENTION,
        3,
      ),
      line(
        "losses",
        (preview?.losses ?? []).flatMap(({ cell }) => cross(cell).map((path) => ({ path }))),
        (d) => d.path.map(centre),
        () => SAFETY,
        3,
      ),
      line(
        "draft",
        draft.length > 0 ? [{ path: [...draft, draft[0] ?? [0, 0]] }] : [],
        (d) => d.path.map(centre),
        () => SAFETY,
      ),
      new LineLayer<Mark>({
        id: "tethers",
        data: agents.filter((m) => m.band > 0),
        getSourcePosition: (m) => raised(m.cell, 0),
        getTargetPosition: (m) => raised(m.cell, height(m)),
        getColor: (m) => rgb(m.colour),
        getWidth: 1,
        transitions: { getSourcePosition: glideMs, getTargetPosition: glideMs },
        parameters: ON_TOP,
      }),
      new IconLayer<Mark>({
        id: "agents",
        data: marks,
        iconAtlas: atlas,
        iconMapping: ICONS,
        getIcon: (m) => m.symbol,
        getPosition: (m) => raised(m.cell, height(m)),
        getPixelOffset: (m) => [m.nudge * PITCH, 0],
        getColor: (m) => rgb(m.colour),
        getSize: 20,
        pickable: true,
        transitions: { getPosition: glideMs },
        parameters: ON_TOP,
      }),
      new TextLayer<Mark>({
        id: "labels",
        data: marks,
        getText: (m) => m.label,
        getPosition: (m) => raised(m.cell, height(m)),
        getPixelOffset: (m) => [m.nudge * PITCH + 13, 0],
        getColor: (m) => rgb(m.labelColour),
        getSize: 12,
        fontFamily: "IBM Plex Mono",
        fontWeight: 500,
        getTextAnchor: "start",
        background: true,
        getBackgroundColor: [16, 18, 21, 190],
        backgroundPadding: [2, 0],
        transitions: { getPosition: glideMs },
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
          () => ATTENTION,
        ),
      );
    }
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
    atlas,
    ground,
    belief,
    beliefTop,
    smoke,
    smokeEdge,
    smokeAhead,
    cols,
    rows,
    centre,
    lonLat,
    raised,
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
function cityLayers(zones: ZoneMeta[], current: string): Layer[] {
  return [
    new PathLayer<ZoneMeta>({
      id: "districts",
      data: zones,
      getPath: (z) => transformerFor(z.center).getBoundaryPolygonLonLat(),
      getColor: (z) => rgb(z.id === current ? ATTENTION : INK_3),
      getWidth: 4,
      widthUnits: "pixels",
    }),
    new TextLayer({
      id: "places",
      data: MUMBAI_ORIENTATION_PLACES,
      getPosition: (d) => d.coordinates,
      getText: (d) => d.name,
      getSize: (d) => (d.importance === "primary" ? 14 : 12),
      getColor: (d) => rgb(d.importance === "primary" ? INK : INK_3),
      getPixelOffset: [0, -14],
      fontFamily: "IBM Plex Sans",
    }),
  ];
}
