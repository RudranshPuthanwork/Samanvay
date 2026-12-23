/** Smoke and fire as soft puffs. Where they are and how thick comes from the measured smoke, cell by cell. */
import type { Cell, Grid } from "../types";
import type { Rgb } from "./palette";

export interface Puff {
  cell: Cell; // Fractions of a cell are allowed
  height: number;
  size: number; // Metres across
  colour: [...Rgb, number];
  phase: number;
}

const SEEN_FROM = 0.05;
const MOST = 700;
const WARM: Rgb = [255, 138, 64];
const THICK: Rgb = [104, 110, 120];
const THIN: Rgb = [176, 188, 198];

/** The same number between 0 and 1 for the same cell every time, so that smoke does not flicker. */
export function scatter(x: number, y: number, n: number): number {
  const v = Math.sin(x * 127.1 + y * 311.7 + n * 74.7) * 43758.5453;
  return v - Math.floor(v);
}

export function smokePuffs(grid: Grid, fire: Cell | null): Puff[] {
  const puffs: Puff[] = [];
  grid.forEach((row, y) =>
    row.forEach((level, x) => {
      if (level < SEEN_FROM) return;
      const near = fire ? Math.max(0, 1 - Math.hypot(x - fire[0], y - fire[1]) / 6) : 0;
      const layers = level > 0.5 ? 3 : level > 0.2 ? 2 : 1;
      for (let n = 0; n < layers; n += 1) {
        const [a, b, c] = [scatter(x, y, n), scatter(x, y, n + 10), scatter(x, y, n + 20)];
        const lift = (n + c) / 3;
        const heat = near * (1 - lift) * 0.75;
        const grey = Math.min(1, level * 1.3) * (1 - 0.5 * lift);
        const shade = [0, 1, 2].map((i) => {
          const base = (THIN[i] ?? 0) + grey * ((THICK[i] ?? 0) - (THIN[i] ?? 0));
          return Math.round(base + heat * ((WARM[i] ?? 0) - base));
        }) as Rgb;
        puffs.push({
          cell: [x + a, y + b],
          height: 5 + lift * (18 + 48 * level),
          size: 26 + 22 * c + 16 * lift,
          colour: [...shade, Math.round(24 + 105 * Math.min(1, level))],
          phase: 2 * Math.PI * a,
        });
      }
    }),
  );
  // Thin smoke goes first when there is too much to draw
  return puffs.length <= MOST ? puffs : puffs.sort((p, q) => q.colour[3] - p.colour[3]).slice(0, MOST);
}

const FLAMES = 16;

/** Flames over the burning cell. Drawn as light, so they add up. */
export function flames(fire: Cell, strength: number, time: number): Puff[] {
  return Array.from({ length: FLAMES }, (_, i) => {
    const [a, b, speed] = [scatter(i, 1, 1), scatter(i, 2, 2), 0.5 + 0.7 * scatter(i, 3, 3)];
    const rise = (time * speed + a) % 1;
    const spread = 1.5 * (1 - 0.6 * rise);
    return {
      cell: [fire[0] + 0.5 + (a - 0.5) * spread * 2, fire[1] + 0.5 + (b - 0.5) * spread * 2],
      height: 3 + 30 * rise * strength,
      size: (20 - 11 * rise) * (0.7 + 0.5 * strength),
      colour: [255, Math.round(190 - 120 * rise), Math.round(80 - 60 * rise), Math.round(190 * (1 - rise))],
      phase: 0,
    };
  });
}

/** A round spot that fades to nothing, as an image for deck.gl. */
export function softSpot(): string {
  const size = 128;
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d");
  if (ctx) {
    const image = ctx.createImageData(size, size);
    for (let y = 0; y < size; y += 1) {
      for (let x = 0; x < size; x += 1) {
        const far = Math.min(1, Math.hypot(x - size / 2 + 0.5, y - size / 2 + 0.5) / (size / 2));
        image.data.set([255, 255, 255, Math.round(255 * (1 - far) ** 2 * (1 + 2 * far))], 4 * (y * size + x));
      }
    }
    ctx.putImageData(image, 0, 0);
  }
  return canvas.toDataURL();
}
