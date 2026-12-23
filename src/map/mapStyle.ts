/**
 * MapLibre style from the DESIGN.md colours. It has no text or icon layers, so the map
 * never asks the network for glyphs or sprites.
 */

import type { StyleSpecification } from "maplibre-gl";

export interface PlaceLabel {
  name: string;
  coordinates: [number, number]; // [lon, lat]
  importance: "primary" | "secondary";
}

export const MUMBAI_ORIENTATION_PLACES: PlaceLabel[] = [
  { name: "Vile Parle West", coordinates: [72.837, 19.1075], importance: "primary" },
  { name: "Andheri", coordinates: [72.8464, 19.1197], importance: "primary" },
  { name: "Bandra", coordinates: [72.8295, 19.0596], importance: "primary" },
  { name: "Dharavi", coordinates: [72.8567, 19.0434], importance: "primary" },
  { name: "Colaba", coordinates: [72.8147, 18.9067], importance: "primary" },
  { name: "Dadar", coordinates: [72.8437, 19.0178], importance: "secondary" },
  { name: "Kurla", coordinates: [72.8797, 19.0657], importance: "secondary" },
  { name: "Worli", coordinates: [72.8181, 19.0134], importance: "secondary" },
  { name: "Chembur", coordinates: [72.8997, 19.0622], importance: "secondary" },
  { name: "Juhu", coordinates: [72.826, 19.0988], importance: "secondary" },
  { name: "Santacruz", coordinates: [72.84, 19.08], importance: "secondary" },
  { name: "Malad", coordinates: [72.8485, 19.186], importance: "secondary" },
  { name: "Borivali", coordinates: [72.8566, 19.2288], importance: "secondary" },
  { name: "Fort", coordinates: [72.8347, 18.9398], importance: "secondary" },
  { name: "Marine Drive", coordinates: [72.8236, 18.9438], importance: "secondary" },
];

/** The basemap. Its buildings are left out of the frame, where the simulated blocks stand. */
export function createMumbaiMapStyle(frame: [number, number][]): StyleSpecification {
  const tiles = `${window.location.origin}/mumbai.pmtiles`;

  return {
    version: 8,
    name: "SAMANVAY Mumbai Offline Basemap",
    sources: {
      protomaps_mumbai: {
        type: "vector",
        url: `pmtiles://${tiles}`,
        attribution: "© OpenStreetMap contributors (ODbL) · Protomaps",
      },
    },
    light: { anchor: "map", color: "#D8E8F4", intensity: 0.42, position: [1.3, 235, 48] },
    sky: {
      "sky-color": "#0A1722",
      "horizon-color": "#2A5470",
      "fog-color": "#163246",
      "sky-horizon-blend": 0.7,
      "horizon-fog-blend": 0.6,
      "fog-ground-blend": 0.4,
    },
    layers: [
      { id: "background", type: "background", paint: { "background-color": "#10212F" } },
      {
        id: "earth",
        type: "fill",
        source: "protomaps_mumbai",
        "source-layer": "earth",
        paint: { "fill-color": "#132838" },
      },
      {
        id: "landuse",
        type: "fill",
        source: "protomaps_mumbai",
        "source-layer": "landuse",
        paint: { "fill-color": "#173142", "fill-opacity": 0.8 },
      },
      {
        id: "water",
        type: "fill",
        source: "protomaps_mumbai",
        "source-layer": "water",
        paint: { "fill-color": "#14587C" },
      },
      {
        id: "roads_minor",
        type: "line",
        source: "protomaps_mumbai",
        "source-layer": "roads",
        minzoom: 11,
        layout: { "line-cap": "round", "line-join": "round" },
        paint: {
          "line-color": "#2B4C62",
          "line-width": ["interpolate", ["exponential", 1.7], ["zoom"], 11, 0.5, 14, 1.2, 16, 4, 18, 14],
        },
      },
      {
        id: "roads_major",
        type: "line",
        source: "protomaps_mumbai",
        "source-layer": "roads",
        filter: ["in", ["get", "kind"], ["literal", ["highway", "major_road"]]],
        layout: { "line-cap": "round", "line-join": "round" },
        paint: {
          "line-color": "#3F6A86",
          "line-width": ["interpolate", ["exponential", 1.7], ["zoom"], 9, 0.8, 13, 2, 16, 6, 18, 18],
        },
      },
      {
        id: "buildings_extrusion",
        type: "fill-extrusion",
        source: "protomaps_mumbai",
        "source-layer": "buildings",
        filter: [">", ["distance", { type: "Polygon", coordinates: [frame] }], 0],
        minzoom: 14,
        paint: {
          "fill-extrusion-color": [
            "interpolate",
            ["linear"],
            ["coalesce", ["get", "height"], 10],
            0,
            "#1C394D",
            40,
            "#2F5A75",
            90,
            "#4C7F9E",
          ],
          "fill-extrusion-height": ["coalesce", ["get", "height"], 10],
          "fill-extrusion-base": 0,
          "fill-extrusion-opacity": 1,
          "fill-extrusion-vertical-gradient": true,
        },
      },
    ],
  };
}
