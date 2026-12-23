import { useEffect, useState } from "react";
import { type ZoneMeta, ZoneCoordinateTransformer } from "../utils/coordinates";

/** Vile Parle West, where the synthetic grid is placed when the zone list cannot be read. */
export const HOME: LonLat = [72.837, 19.1075];
type LonLat = [number, number];

export const transformerFor = (centre: LonLat): ZoneCoordinateTransformer =>
  new ZoneCoordinateTransformer(centre[0], centre[1]);

/** The five prepared districts, for the city view. */
export function useZones(): ZoneMeta[] {
  const [zones, setZones] = useState<ZoneMeta[]>([]);
  useEffect(() => {
    const stop = new AbortController();
    fetch("/api/zones", { signal: stop.signal })
      .then((r) => r.json())
      .then((d: { zones: ZoneMeta[] }) => setZones(d.zones))
      .catch(() => undefined); // The map works without the outlines
    return () => stop.abort();
  }, []);
  return zones;
}
