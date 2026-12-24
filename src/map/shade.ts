/** Shades on the ground, drawn once into a picture that lies flat under the buildings. */
import type { Cell } from "../types";

export interface Block {
  ring: Cell[]; // In grid cells
  height: number; // Metres
}

const PX = 14; // For one cell
export const SPARE = 10; // Cells round the area, for shades that leave it
const CELL_M = 10;
/** Cells of shade for each metre of height. The sun stands in the south-west, as for the lit walls. */
const SUN: Cell = [0.93 / CELL_M, -0.62 / CELL_M];

function shape(ctx: CanvasRenderingContext2D, ring: Cell[]) {
  ctx.beginPath();
  ring.forEach(([x, y], i) => (i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y)));
  ctx.closePath();
  ctx.fill();
}

export function shadePicture(
  blocks: Block[],
  [cols, rows]: Cell,
  [red, green, blue, alpha]: number[],
): HTMLCanvasElement {
  const canvas = document.createElement("canvas");
  canvas.width = (cols + 2 * SPARE) * PX;
  canvas.height = (rows + 2 * SPARE) * PX;
  const ctx = canvas.getContext("2d");
  if (!ctx) return canvas;
  ctx.setTransform(PX, 0, 0, PX, SPARE * PX, SPARE * PX);
  ctx.fillStyle = `rgb(${red}, ${green}, ${blue})`;
  for (const { ring, height } of blocks) {
    const [dx, dy] = [SUN[0] * height, SUN[1] * height];
    const moved = ring.map(([x, y]): Cell => [x + dx, y + dy]);
    shape(ctx, moved);
    ring.forEach((a, i) => {
      const next = (i + 1) % ring.length;
      const [b, c, d] = [ring[next], moved[next], moved[i]];
      if (b && c && d) shape(ctx, [a, b, c, d]);
    });
  }
  // Shades lie over each other, so the whole picture is made see-through at the end and not shade by shade.
  const soft = document.createElement("canvas");
  [soft.width, soft.height] = [canvas.width / 2, canvas.height / 2]; // Half as sharp gives soft edges
  const out = soft.getContext("2d");
  if (!out) return canvas;
  out.globalAlpha = (alpha ?? 255) / 255;
  out.drawImage(canvas, 0, 0, soft.width, soft.height);
  return soft;
}
