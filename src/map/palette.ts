/** Colours of DESIGN.md 3.2. The city is neutral, so that only the mission has colour. */

export type Rgb = [number, number, number];

export interface Palette {
  ground: string;
  ink: string;
  ink3: string;
  accent: string; // What is selected or being looked at
  attention: string; // Not settled yet: a report to check, a place where someone may be
  safety: string;
  fact: string;
  link: string; // Radio
  onSignal: string; // Text on a survivor label
  labelBack: string;
  outline: string; // Under routes, so they stay readable over buildings
  frame: string;
  terrain: Record<string, string>;
  standing: [string, string]; // From a low block to a tower
  fallen: [string, string];
  roof: string;
  cast: [...Rgb, number];
  windows: Rgb | null; // Lit windows, at night only
  water: string;
  shore: string;
  smoke: [Rgb, Rgb]; // Thick, thin
  agents: Record<string, string>;
  city: {
    background: string;
    land: string;
    green: string;
    water: string;
    lane: string;
    road: string;
    blocks: [string, string, string]; // At 0, 40 and 90 m
    shade: number; // How much darker the far side of a block is
    cast: string;
    sky: string;
    horizon: string;
    haze: string;
  };
}

const DARK: Palette = {
  ground: "#16191D",
  ink: "#F3F4F6",
  ink3: "#98A0AA",
  accent: "#6FA8E8",
  attention: "#E6AE48",
  safety: "#F0705A",
  fact: "#5FC08E",
  link: "#7FA9D6",
  onSignal: "#16191D",
  labelBack: "#16191D",
  outline: "#0E1013",
  frame: "#C4CAD2",
  terrain: {
    road: "#353B43",
    open: "#1F2328",
    building: "#59626D",
    rubble: "#8C6B4F",
    water: "#2D4F69",
    base: "#16191D",
  },
  standing: ["#666F7A", "#C6CCD3"],
  fallen: ["#98714F", "#5A4738"],
  roof: "#E4E8EC",
  cast: [4, 6, 9, 150],
  windows: null,
  water: "#36688C",
  shore: "#8FB6D3",
  smoke: [
    [104, 106, 110],
    [172, 176, 181],
  ],
  agents: {
    "scout-1": "#6FA8E8",
    "scout-2": "#62C2BC",
    "cargo-1": "#D8C98C",
    "rover-1": "#E09F84",
    "relay-1": "#CDD3DA",
  },
  city: {
    background: "#1A1D21",
    land: "#1D2125",
    green: "#22272B",
    water: "#24455C",
    lane: "#343A41",
    road: "#4B535D",
    blocks: ["#2A2F35", "#424A53", "#626C77"],
    shade: 0.42,
    cast: "#121417",
    sky: "#111316",
    horizon: "#39414A",
    haze: "#23282E",
  },
};

const LIGHT: Palette = {
  ground: "#F4F5F7",
  ink: "#14181D",
  ink3: "#5B6570",
  accent: "#1F5FA8",
  attention: "#A86500",
  safety: "#C0341F",
  fact: "#1F7A4D",
  link: "#3F73A8",
  onSignal: "#FFFFFF",
  labelBack: "#FFFFFF",
  outline: "#FFFFFF",
  frame: "#3A4550",
  terrain: {
    road: "#FFFFFF",
    open: "#E3E7EB",
    building: "#A3B0BD",
    rubble: "#B98D66",
    water: "#9CC0DC",
    base: "#FFFFFF",
  },
  standing: ["#9FB2C6", "#6E8AA8"],
  fallen: ["#B79275", "#8A6A54"],
  roof: "#4C5A68",
  cast: [34, 48, 66, 92],
  windows: null,
  water: "#7FB0D4",
  shore: "#3F78A5",
  smoke: [
    [74, 77, 82],
    [128, 133, 140],
  ],
  agents: {
    "scout-1": "#1F5FA8",
    "scout-2": "#0E6F68",
    "cargo-1": "#735600",
    "rover-1": "#A03C1C",
    "relay-1": "#3F4A56",
  },
  city: {
    background: "#E8EBEE",
    land: "#ECEEF1",
    green: "#E2E7E5",
    water: "#BBD2E3",
    lane: "#FAFBFC",
    road: "#FFFFFF",
    blocks: ["#E6E9EC", "#DCE1E5", "#CCD3DA"],
    shade: 0.2,
    cast: "#CBD3DB",
    sky: "#C9DAE8",
    horizon: "#F1F4F6",
    haze: "#E8EDF1",
  },
};

/** The dark map with the lights on, for a disaster at night. */
const NIGHT: Palette = {
  ...DARK,
  standing: ["#3B444F", "#6B7682"],
  fallen: ["#7A5B42", "#4A3A2F"],
  roof: "#8A95A1",
  windows: [255, 206, 132],
};

export const paletteOf = (light: boolean, night = false): Palette => (night ? NIGHT : light ? LIGHT : DARK);

/** The disaster that happens after dark. Its map is dark in both themes. */
export const isNight = (family: string): boolean => family === "F4";

export const agentColour = (palette: Palette, id: string): string => palette.agents[id] ?? palette.ink;

export const rgb = (hex: string): Rgb => [
  parseInt(hex.slice(1, 3), 16),
  parseInt(hex.slice(3, 5), 16),
  parseInt(hex.slice(5, 7), 16),
];

/** Part of the way from one colour to another. */
export const mix = (from: string, to: string, share: number): Rgb => {
  const [a, b] = [rgb(from), rgb(to)];
  return [0, 1, 2].map((i) => Math.round((a[i] ?? 0) + share * ((b[i] ?? 0) - (a[i] ?? 0)))) as Rgb;
};

/** Belief is drawn relative to the most likely cell, because real values stay small. */
export const BELIEF_FLOOR = 0.02;
export const SMOKE_EDGE = 0.2; // Risk to drones starts here
export const SMOKE_CLOSED = 0.5; // The shield keeps drones out from here
