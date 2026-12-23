import { useEffect, useMemo, useRef, useState } from "react";
import { contours } from "d3-contour";
import type { Cell, Grid, MapProps, Pin } from "../types";
import { agentMarks, cross, searchPeak, routes, survivorMarks } from "../map/marks";
import { SMOKE_CLOSED, SMOKE_EDGE, agentColour, mix, paletteOf, rgb } from "../map/palette";
import { useLight } from "../lib/theme";
import { damage, placeBuildings, useFootprints } from "../lib/zone";
import { drawSymbol } from "../map/symbols";

const NO_PINS: Pin[] = [];
const HIT_PX = 18;
const PITCH = 46;
const FAINT = 0.08; // Belief below this share of the peak is not drawn // Room for a symbol and its two-letter label

/** The mission area as a flat plate on a 2D canvas. Needs no graphics card. */
export function PlateMap(props: MapProps) {
  const { frame, scenario, layers, selected, trails, preview, draft, focus, picking, pins = NO_PINS } = props;
  const palette = paletteOf(useLight());
  const box = useRef<HTMLDivElement | null>(null);
  const canvas = useRef<HTMLCanvasElement | null>(null);
  const [size, setSize] = useState({ width: 0, height: 0 });
  const [cols, rows] = scenario.grid_size;
  const footprints = useFootprints(scenario.zone, scenario.zone_mapped);
  const buildings = useMemo(() => placeBuildings(footprints, [cols, rows]), [footprints, cols, rows]);
  const unit = Math.min(size.width / cols, size.height / rows);
  const left = (size.width - unit * cols) / 2;
  const top = (size.height - unit * rows) / 2;

  useEffect(() => {
    if (!box.current) return;
    const watcher = new ResizeObserver(([entry]) => {
      if (entry) setSize({ width: Math.floor(entry.contentRect.width), height: Math.floor(entry.contentRect.height) });
    });
    watcher.observe(box.current);
    return () => watcher.disconnect();
  }, []);

  useEffect(() => {
    const ctx = canvas.current?.getContext("2d");
    if (!ctx || !canvas.current || unit <= 0) return;
    const ratio = window.devicePixelRatio || 1;
    canvas.current.width = size.width * ratio;
    canvas.current.height = size.height * ratio;
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    ctx.fillStyle = palette.ground;
    ctx.fillRect(0, 0, size.width, size.height);

    const at = ([x, y]: Cell): Cell => [left + (x + 0.5) * unit, top + (y + 0.5) * unit];
    const fillCells = (paint: (x: number, y: number) => string | null) => {
      for (let y = 0; y < rows; y++) {
        for (let x = 0; x < cols; x++) {
          const colour = paint(x, y);
          if (colour === null) continue;
          ctx.fillStyle = colour;
          const [px, py] = [Math.round(left + x * unit), Math.round(top + y * unit)];
          ctx.fillRect(px, py, Math.round(left + (x + 1) * unit) - px, Math.round(top + (y + 1) * unit) - py);
        }
      }
    };
    const line = (path: Cell[], colour: string, width: number, dash: number[] = []) => {
      ctx.strokeStyle = colour;
      ctx.lineWidth = width;
      ctx.setLineDash(dash);
      ctx.beginPath();
      path.map(at).forEach(([x, y], i) => (i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y)));
      ctx.stroke();
      ctx.setLineDash([]);
    };
    const outline = (grid: Grid, level: number, colour: string, dash: number[]) => {
      ctx.strokeStyle = colour;
      ctx.lineWidth = 1.5;
      ctx.setLineDash(dash);
      for (const shape of contours().size([cols, rows]).thresholds([level])(grid.flat())) {
        for (const ring of shape.coordinates.flat()) {
          ctx.beginPath();
          ring.forEach(([x = 0, y = 0], i) => {
            const [px, py] = [left + x * unit, top + y * unit];
            if (i === 0) ctx.moveTo(px, py);
            else ctx.lineTo(px, py);
          });
          ctx.stroke();
        }
      }
      ctx.setLineDash([]);
    };

    fillCells((x, y) => {
      const kind = frame.terrain[y]?.[x] ?? "open";
      // Mapped buildings are drawn as their real outline further down.
      return palette.terrain[kind === "building" && buildings.length > 0 ? "open" : kind] ?? null;
    });
    ctx.save();
    ctx.beginPath();
    ctx.rect(left, top, unit * cols, unit * rows);
    ctx.clip();
    const high = searchPeak(frame.belief_heatmap);
    const believed = ([x, y]: Cell) => Math.min(1, (frame.belief_heatmap[y]?.[x] ?? 0) / high);
    const housed = new Set<string>();
    for (const building of buildings) {
      const wreck = damage(building, frame.terrain);
      const share = building.cells.reduce((sum, cell) => sum + believed(cell), 0) / building.cells.length;
      building.cells.forEach((cell) => housed.add(cell.join()));
      const [r, g, b] = mix(palette.terrain.building ?? palette.ink, palette.fallen[0], wreck);
      const tint = layers.belief && share > FAINT ? 0.6 * share : 0;
      const [r2, g2, b2] = rgb(palette.attention);
      ctx.fillStyle = `rgb(${[r + tint * (r2 - r), g + tint * (g2 - g), b + tint * (b2 - b)].map(Math.round).join()})`;
      ctx.beginPath();
      building.coords.forEach(([x, y], i) => {
        if (i === 0) ctx.moveTo(left + x * unit, top + y * unit);
        else ctx.lineTo(left + x * unit, top + y * unit);
      });
      ctx.fill();
    }
    ctx.restore();
    if (layers.belief) {
      fillCells((x, y) => {
        const share = housed.has(`${x},${y}`) ? 0 : believed([x, y]);
        return share > FAINT ? `rgba(${rgb(palette.attention).join()}, ${(0.45 * share).toFixed(3)})` : null;
      });
    }
    if (layers.smoke) {
      fillCells((x, y) => {
        const level = frame.plume[y]?.[x] ?? 0;
        return level > 0.05 ? `rgba(${palette.smoke[1].join()}, ${(0.55 * level).toFixed(3)})` : null;
      });
      outline(frame.plume, SMOKE_CLOSED, palette.safety, []);
      outline(frame.plume, SMOKE_EDGE, `rgba(${rgb(palette.safety).join()}, 0.6)`, []);
    }
    if (layers.forecast) outline(frame.plume_forecast, SMOKE_CLOSED, palette.safety, [5, 4]);
    ctx.strokeStyle = palette.safety;
    ctx.lineWidth = 1;
    for (const cell of frame.no_fly) {
      const [x, y] = at(cell);
      ctx.beginPath();
      ctx.moveTo(x - unit / 2, y + unit / 2);
      ctx.lineTo(x + unit / 2, y - unit / 2);
      ctx.stroke();
    }

    if (layers.radio) {
      for (const [a, b] of frame.radio_edges) {
        const ends = [a, b].map((id) => (id === "base" ? scenario.base : frame.agents[id]?.pos));
        if (ends[0] && ends[1]) line([ends[0], ends[1]], palette.ink3, 1);
      }
    }
    for (const [id, trail] of Object.entries(trails)) {
      ctx.globalAlpha = 0.4;
      line(trail, agentColour(palette, id), 1);
      ctx.globalAlpha = 1;
    }
    if (layers.routes && preview === null) {
      for (const agent of Object.values(frame.agents)) {
        ctx.globalAlpha = 0.3;
        if (agent.ghost_route.length > 1) line(agent.ghost_route, agentColour(palette, agent.id), 1);
        ctx.globalAlpha = 1;
      }
      for (const { id, path } of routes({ frame, selected })) line(path, agentColour(palette, id), 2, [6, 4]);
    }
    for (const path of preview?.routes ?? []) line(path, palette.accent, 2);
    for (const { cell } of preview?.losses ?? []) {
      for (const stroke of cross(cell)) line(stroke, palette.safety, 2);
    }
    if (draft.length > 0) {
      line([...draft, draft[0] ?? [0, 0]], palette.safety, 2);
      for (const corner of draft) {
        const [x, y] = at(corner);
        ctx.fillStyle = palette.safety;
        ctx.fillRect(x - 3, y - 3, 6, 6);
      }
    }

    ctx.font = '600 13px "IBM Plex Sans", sans-serif';
    ctx.textBaseline = "middle";
    const r = Math.max(7, Math.min(12, unit * 0.75));
    const label = (text: string, right: number, y: number, colour: string) => {
      const { width } = ctx.measureText(text);
      // At the right edge the text goes to the left of its mark.
      const x = right + width + 2 > size.width ? right - width - 2 * (r + 5) : right;
      ctx.fillStyle = palette.ground;
      ctx.fillRect(x - 3, y - 9, width + 6, 18);
      ctx.fillStyle = colour;
      ctx.fillText(text, x, y + 0.5);
    };
    for (const mark of [...survivorMarks(frame, palette), ...agentMarks(frame, scenario, selected, palette)]) {
      const [cx, y] = at(mark.cell);
      const x = cx + mark.nudge * PITCH;
      drawSymbol(ctx, mark.symbol, x, y, r, mark.colour, palette.ground);
      label(mark.label, x + r + 4, y, mark.labelColour);
    }
    for (const pin of pins) {
      const [x, y] = at(pin.cell);
      if (pin.kind === "rubble" || pin.kind === "water") {
        ctx.fillStyle = palette.terrain[pin.kind] ?? palette.ink;
        ctx.fillRect(x - unit / 2, y - unit / 2, Math.ceil(unit), Math.ceil(unit));
        ctx.strokeStyle = palette.ink3;
        ctx.lineWidth = 1;
        ctx.strokeRect(x - unit / 2, y - unit / 2, unit, unit);
        continue;
      }
      ctx.strokeStyle = pin.kind === "survivor" ? palette.safety : palette.attention;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(x - r, y);
      ctx.lineTo(x + r, y);
      ctx.moveTo(x, y - r);
      ctx.lineTo(x, y + r);
      ctx.stroke();
      label(pin.label, x + r + 4, y, palette.ink);
    }
    if (focus) {
      const [x, y] = at(focus);
      ctx.strokeStyle = palette.accent;
      ctx.lineWidth = 2;
      ctx.strokeRect(x - 14, y - 14, 28, 28);
    }

    const metres = 100;
    const bar = (metres / 10) * unit;
    ctx.fillStyle = palette.ink;
    ctx.fillRect(size.width - bar - 14, size.height - 72, bar, 2);
    ctx.textAlign = "right";
    ctx.fillText(`${metres} m`, size.width - 14, size.height - 82);
    ctx.fillText("N", size.width - 14, size.height - 132);
    ctx.fillRect(size.width - 18.5, size.height - 122, 1, 18);
    ctx.textAlign = "left";
  }, [
    palette,
    frame,
    scenario,
    layers,
    selected,
    trails,
    preview,
    draft,
    focus,
    pins,
    size,
    unit,
    left,
    top,
    cols,
    rows,
    buildings,
  ]);

  const cellAt = (clientX: number, clientY: number): Cell | null => {
    const rect = canvas.current?.getBoundingClientRect();
    if (!rect) return null;
    const x = Math.floor((clientX - rect.left - left) / unit);
    const y = Math.floor((clientY - rect.top - top) / unit);
    return x >= 0 && y >= 0 && x < cols && y < rows ? [x, y] : null;
  };
  const click = (e: React.MouseEvent) => {
    const cell = cellAt(e.clientX, e.clientY);
    if (picking) {
      if (cell) props.onCell(cell);
      return;
    }
    const rect = e.currentTarget.getBoundingClientRect();
    const [mx, my] = [e.clientX - rect.left, e.clientY - rect.top];
    const hit = agentMarks(frame, scenario, selected, palette).find(
      (m) =>
        m.agent !== null &&
        Math.hypot(left + (m.cell[0] + 0.5) * unit + m.nudge * PITCH - mx, top + (m.cell[1] + 0.5) * unit - my) <
          HIT_PX,
    );
    if (hit) props.onAgent(hit.agent);
    else if (cell) props.onCell(cell);
  };

  return (
    <div ref={box} className="h-full w-full overflow-hidden bg-ground">
      <canvas
        ref={canvas}
        style={{ width: size.width, height: size.height }}
        className={picking ? "cursor-crosshair" : ""}
        role="img"
        aria-label="Map of the mission area. The agent table and the log hold the same information as text."
        onClick={click}
        onMouseMove={(e) => props.onHover(cellAt(e.clientX, e.clientY))}
        onMouseLeave={() => props.onHover(null)}
      />
    </div>
  );
}
