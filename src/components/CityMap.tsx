import { Suspense, useState } from "react";
import type { MapProps } from "../types";
import { MumbaiMap, hasWebGl } from "../map/city";
import { useLight } from "../lib/theme";
import { CityStill } from "./Headline";
import { isNight } from "../map/palette";
import { PlateMap } from "./PlateMap";

interface CityMapProps extends MapProps {
  tour?: boolean;
  flat?: boolean;
}

/** The mission area in 3D from one viewpoint, or as the flat map where there is no graphics card. */
export function CityMap({ tour = false, flat = false, ...map }: CityMapProps) {
  const light = useLight();
  const [solid, setSolid] = useState(hasWebGl);
  if (flat || !solid) return <PlateMap {...map} />;
  return (
    <Suspense fallback={<CityStill light={light && !isNight(map.scenario.family)} />}>
      <MumbaiMap
        key={`${map.scenario.zone}-${light}-${isNight(map.scenario.family)}`}
        {...map}
        camera="oblique"
        follow={false}
        tour={tour}
        onFailure={() => setSolid(false)}
      />
    </Suspense>
  );
}
