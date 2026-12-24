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

/** The same number between 0 and 1 for the same cell every time, so that smoke does not flicker. */
export function scatter(x: number, y: number, n: number): number {
  const v = Math.sin(x * 127.1 + y * 311.7 + n * 74.7) * 43758.5453;
  return v - Math.floor(v);
}

export function smokePuffs(grid: Grid, fire: Cell | null, [thick, thin]: [Rgb, Rgb]): Puff[] {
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
          const base = (thin[i] ?? 0) + grey * ((thick[i] ?? 0) - (thin[i] ?? 0));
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

const FLAMES = 18;

/** Flames over the burning cell. Each one leaps up, thins and goes out. */
export function flames(fire: Cell, strength: number, time: number): Puff[] {
  return Array.from({ length: FLAMES }, (_, i) => {
    const [a, b, speed] = [scatter(i, 1, 1), scatter(i, 2, 2), 0.7 + 0.8 * scatter(i, 3, 3)];
    const age = (time * speed + scatter(i, 4, 4)) % 1;
    const size = (13 + 15 * scatter(i, 5, 5)) * (0.6 + 0.6 * strength) * (0.55 + 0.75 * Math.sin(Math.PI * age ** 0.7));
    return {
      cell: [fire[0] + 0.5 + (a - 0.5) * 2.4, fire[1] + 0.5 + (b - 0.5) * 2.4],
      height: size / 2 + 9 * age * strength,
      size,
      colour: [255, Math.round(178 - 92 * age), Math.round(66 - 36 * age), Math.round(225 * (1 - age ** 2))],
      phase: 0,
    };
  });
}

/** A picture of white with the given cover, 0 to 1, for deck.gl to colour. */
function picture(cover: (x: number, y: number) => number): string {
  const size = 128;
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d");
  if (ctx) {
    const image = ctx.createImageData(size, size);
    for (let y = 0; y < size; y += 1) {
      for (let x = 0; x < size; x += 1) {
        const alpha = cover((2 * x + 1) / size - 1, (2 * y + 1) / size - 1);
        image.data.set([255, 255, 255, Math.round(255 * Math.max(0, alpha))], 4 * (y * size + x));
      }
    }
    ctx.putImageData(image, 0, 0);
  }
  return canvas.toDataURL();
}

/** A round spot that fades to nothing. */
export const softSpot = () =>
  picture((x, y) => {
    const far = Math.min(1, Math.hypot(x, y));
    return (1 - far) ** 2 * (1 + 2 * far);
  });

/** One tongue of a flame: wide and round at the bottom, a point at the top. */
export const tongue = () =>
  picture((x, y) => {
    const up = (1 - y) / 2; // 0 at the bottom of the picture
    const half = 0.62 * Math.sin(Math.PI * up ** 0.55) ** 0.9 * (1 - 0.35 * up);
    if (half <= 0.01) return 0;
    const across = Math.abs(x - 0.12 * Math.sin(5 * up)) / half;
    return across >= 1 ? 0 : Math.min(1, 2.2 * (1 - across)) * Math.min(1, 6 * up) * (1 - 0.45 * up);
  });
