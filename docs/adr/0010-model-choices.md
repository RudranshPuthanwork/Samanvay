# ADR 0010: where the build departs from the specification

Status: accepted for M0, December 2026. Review before the evaluation freeze in M5.

| Topic | What was built | Why | Consequence |
|---|---|---|---|
| Smoke and drones | Smoke above 0.2 adds a loss rate per second. The shield refuses 0.5 and above | A hard edge gave no trade between risk and speed, so there was no real question for the commander | The rate is an ASSUMPTION. M5 must vary it |
| Number of futures | Always 64, looking 600 s ahead | Cutting the count by wall-clock time makes the same seed give different decisions | A slow machine runs slower instead of deciding differently |
| Inside a rollout | Agents follow their planned schedules. They do not replan inside a future | Replanning in every future is too slow for one laptop | Forecasts are cautious about long horizons |
| Search | A block can be swept again when the belief says a survivor may have been missed | One pass finds about 75 % per look | Later passes compete with rescues for time |
| Escalation | The commander sees every plan on the Pareto front, and plans that end alike in every future appear once | Showing only the two extremes hid good middle plans | Up to about four options |
| Terrain | 10 m cells from OpenStreetMap. A road beats a building in the same cell | Lanes narrower than a cell would vanish | Narrow lanes look wider than they are |

## Limits to say out loud

- The base and its yard are placed at the north-west corner of every zone. They are not real.
- Building outlines are what volunteers have mapped. Dharavi and Colaba have large unmapped parts, which the simulation treats as open ground.
- Many building heights are estimated from the footprint area.
- Collapse probability depends on distance from the epicentre and random noise. It ignores the kind of building, because we have no data for that.
