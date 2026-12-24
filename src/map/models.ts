/**
 * The robots as small 3D models, built from boxes and cylinders in metres, with z up and the nose
 * towards +y. They are drawn several times larger than life, or nobody could see them over a city.
 */
import type { Symbol } from "./symbols";

export interface Model {
  positions: Float32Array;
  normals: Float32Array;
  colors: Float32Array;
}

type Vec = [number, number, number];

class Builder {
  private positions: number[] = [];
  private normals: number[] = [];
  private colors: number[] = [];

  private triangle(a: Vec, b: Vec, c: Vec, normal: Vec, shade: number) {
    this.positions.push(...a, ...b, ...c);
    for (let i = 0; i < 3; i += 1) {
      this.normals.push(...normal);
      this.colors.push(shade, shade, shade);
    }
  }

  /** A box round a centre, turned about the vertical by an angle in radians. */
  box([cx, cy, cz]: Vec, [sx, sy, sz]: Vec, shade: number, turn = 0): this {
    const [cos, sin] = [Math.cos(turn), Math.sin(turn)];
    const at = (x: number, y: number, z: number): Vec => [
      cx + (x * sx * cos - y * sy * sin) / 2,
      cy + (x * sx * sin + y * sy * cos) / 2,
      cz + (z * sz) / 2,
    ];
    const face = (a: Vec, b: Vec, c: Vec, d: Vec, [nx, ny, nz]: Vec) => {
      const normal: Vec = [nx * cos - ny * sin, nx * sin + ny * cos, nz];
      this.triangle(at(...a), at(...b), at(...c), normal, shade);
      this.triangle(at(...a), at(...c), at(...d), normal, shade);
    };
    face([-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1], [0, 0, 1]);
    face([-1, 1, -1], [1, 1, -1], [1, -1, -1], [-1, -1, -1], [0, 0, -1]);
    face([-1, -1, -1], [1, -1, -1], [1, -1, 1], [-1, -1, 1], [0, -1, 0]);
    face([1, 1, -1], [-1, 1, -1], [-1, 1, 1], [1, 1, 1], [0, 1, 0]);
    face([1, -1, -1], [1, 1, -1], [1, 1, 1], [1, -1, 1], [1, 0, 0]);
    face([-1, 1, -1], [-1, -1, -1], [-1, -1, 1], [-1, 1, 1], [-1, 0, 0]);
    return this;
  }

  /** A cone frustum, or a cylinder, standing on z, or lying along x. */
  barrel([cx, cy, z]: Vec, low: number, high: number, tall: number, shade: number, sides = 14, lying = false): this {
    const at = (x: number, y: number, up: number): Vec =>
      lying ? [cx + up - tall / 2, cy + x, z + y] : [cx + x, cy + y, z + up];
    const turned = (x: number, y: number, up: number): Vec => (lying ? [up, x, y] : [x, y, up]);
    for (let i = 0; i < sides; i += 1) {
      const [a, b] = [(2 * Math.PI * i) / sides, (2 * Math.PI * (i + 1)) / sides];
      const [ca, sa, cb, sb] = [Math.cos(a), Math.sin(a), Math.cos(b), Math.sin(b)];
      const mid = (a + b) / 2;
      const side = turned(Math.cos(mid), Math.sin(mid), 0);
      const [p, q] = [at(low * ca, low * sa, 0), at(low * cb, low * sb, 0)];
      const [r, s] = [at(high * cb, high * sb, tall), at(high * ca, high * sa, tall)];
      this.triangle(p, q, r, side, shade);
      this.triangle(p, r, s, side, shade);
      this.triangle(at(0, 0, tall), s, r, turned(0, 0, 1), shade);
      this.triangle(at(0, 0, 0), q, p, turned(0, 0, -1), shade);
    }
    return this;
  }

  build(): Model {
    return {
      positions: new Float32Array(this.positions),
      normals: new Float32Array(this.normals),
      colors: new Float32Array(this.colors),
    };
  }
}

const DARK = 0.3;
const MID = 0.62;

/** Arms and motors at equal angles. The rotor discs are a model of their own, because they are see-through. */
function frame(arms: number, reach: number): Builder {
  const body = new Builder();
  for (let i = 0; i < arms; i += 1) {
    const angle = (2 * Math.PI * (i + 0.5)) / arms;
    const [x, y] = [Math.sin(angle) * reach, Math.cos(angle) * reach];
    body.box([x / 2, y / 2, 0.4], [1.3, reach, 0.9], MID, -angle);
    body.barrel([x, y, -0.6], 1.2, 1, 2.6, DARK, 8);
  }
  return body;
}

function discs(arms: number, reach: number, radius: number): Model {
  const rotors = new Builder();
  for (let i = 0; i < arms; i += 1) {
    const angle = (2 * Math.PI * (i + 0.5)) / arms;
    rotors.barrel([Math.sin(angle) * reach, Math.cos(angle) * reach, 2.1], radius, radius, 0.25, 1, 18);
  }
  return rotors.build();
}

const scout = frame(4, 8)
  .box([0, 0, 0.6], [5, 8.5, 2.6], 1)
  .box([0, 1.4, 2.2], [3.2, 4, 1.2], DARK)
  .barrel([0, 3.6, -3], 1.5, 1.8, 2.4, DARK, 10)
  .build();
const cargo = frame(6, 9.5)
  .box([0, 0, 0.8], [6.5, 8, 3], 1)
  .box([0, 0, -3.6], [7, 7, 5], 0.86)
  .box([0, 0, -3.6], [7.2, 1.6, 5.2], DARK)
  .build();
const relay = frame(4, 8)
  .barrel([0, 0, -0.8], 4, 3.4, 3, 1, 12)
  .barrel([0, 0, 2.2], 0.5, 0.3, 11, 1, 6)
  .barrel([0, 0, 9], 2.6, 0.6, 1.6, MID, 12)
  .build();
const rover = (() => {
  const car = new Builder()
    .box([0, 0, 3.4], [9, 15, 3.2], 1)
    .box([0, -2, 5.9], [7.4, 8.5, 2.2], 0.8)
    .barrel([0, 5, 5], 0.5, 0.5, 5.5, MID, 6)
    .box([0, 5.2, 11], [4, 2, 2], DARK);
  for (const side of [-1, 1]) {
    for (const along of [-5.4, 0, 5.4]) car.barrel([side * 5.2, along, 2.3], 2.3, 2.3, 2, DARK, 12, true);
  }
  return car.build();
})();

export const MODELS: Record<"scout" | "cargo" | "relay" | "rover", Model> = { scout, cargo, relay, rover };
export const ROTORS: Record<"scout" | "cargo" | "relay", Model> = {
  scout: discs(4, 8, 4.6),
  cargo: discs(6, 9.5, 4.4),
  relay: discs(4, 8, 4.6),
};
export type Flyer = keyof typeof ROTORS;
export const isFlyer = (symbol: Symbol): symbol is Flyer => symbol in ROTORS;

/** The aid kit that a drone lets down: a crate on lines under a flat canopy. */
export const PARCEL: Model = new Builder()
  .box([0, 0, 2.5], [5, 5, 5], 1)
  .box([0, 0, 2.5], [5.2, 1.2, 5.2], DARK)
  .box([2.2, 0, 8], [0.25, 0.25, 7], MID)
  .box([-2.2, 0, 8], [0.25, 0.25, 7], MID)
  .barrel([0, 0, 11], 5.5, 2.5, 2.4, 1, 12)
  .build();

/** What a scout's camera sees: a pyramid from the drone to a square of 1 by 1 on the ground, 1 high. */
export const VIEW: Model = (() => {
  const corners: Vec[] = [
    [-0.5, -0.5, -1],
    [0.5, -0.5, -1],
    [0.5, 0.5, -1],
    [-0.5, 0.5, -1],
  ];
  const positions: number[] = [];
  corners.forEach((corner, i) => positions.push(0, 0, 0, ...corner, ...(corners[(i + 1) % 4] ?? corner)));
  const size = positions.length;
  return {
    positions: new Float32Array(positions),
    normals: new Float32Array(positions.map((_, i) => (i % 3 === 2 ? 1 : 0))),
    colors: new Float32Array(size).fill(1),
  };
})();

/** Attributes in the form that deck.gl reads. */
export const meshOf = ({ positions, normals, colors }: Model) => ({
  attributes: {
    positions: { value: positions, size: 3 },
    normals: { value: normals, size: 3 },
    colors: { value: colors, size: 3 },
    texCoords: { value: new Float32Array((positions.length / 3) * 2), size: 2 },
  },
});
