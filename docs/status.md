# SAMANVAY status

Updated 23 December 2026, on branch `feat/m0-honest-mission`.

## Built and tested

- Simulated world with four disasters: earthquake, flood, chemical fire, and an earthquake at night with weak radio
- Five real zones and a practice grid (buildings, roads and water from OpenStreetMap, 10 m cells)
- Belief map, search sweeps, checks of uncertain reports, regret auction, relay placement, leases, base radio queue
- Foresight: every plan tried in the same 64 futures, paired comparison, fact, value and policy classes, and the places where a plan loses an agent
- Safety shield over whole routes, escalation with a timed default, operator orders and closed zones
- Decision records with checked explanations, signed run log, `verify-log`, `replay`, `doctor`, `keygen`
- Console, redesigned on 24 December (DESIGN.md): 3D first screen, Brief, Operate, Compare, Review, walkthrough, scenario lab, results, shared links, keyboard sheet, light theme (default) and graphite dark theme
- Every control used by hand-written script in the running app on 24 December: 24 disaster and area pairs, tour, four rivals, lab, links, recordings. Five faults found and fixed (closing a zone and a B3 link crashed in the browser, no start after the lab, hidden scale bar, overlapping chart labels)
- Movement on the map (DESIGN.md 6.0): shades, flowing routes, radio, wind, scans, deliveries, aftershocks, a night map, orbit and chase cameras, and a rescue timeline in the review
- Closed zones follow the winding rule, so an outline that crosses itself closes all it goes round. The evaluation never closes a zone. At commit 50dbbf7, 118 of 118 repeated missions gave the registered results
- Map labels that move apart, a map without deck.gl transitions (they stalled the graphics card), and a link to the results that works during a mission. On an Intel Iris Xe laptop the version before this ran at about 50 pictures a second with a fire on screen. This one is not measured there yet
- `npm audit` lists `image-size`, through `@deck.gl/mesh-layers`. Only the command line tool of `texture-compressor` uses it, and it is not in the built app
- New agent types declared as data, with the inspection crawler as the example
- Website version: the same Python in the browser, recorded missions on phones, the headers of `vercel.json` applied by the local test server
- Case study with eight figures that run the planner's code
- Evaluation: four baselines, two alternative rules for asking, targets written first, run registry, statistics, results view
- Technical report built from the registry
- Import rules, strict typing, lint, design gate, 13 browser tests with accessibility checks

- Windows: all Python and console tests, `doctor`, a full mission with replay, and both builds on the owner's laptop. A full mission in Bandra (seed 7) ends in the same decision hash there and on Linux
- Evaluation finished: 4,350 missions, no errors, 8 of 11 judged targets met. Missed: agents lost, questions worth asking, seconds in dense smoke (143 of 144 s are drones that had already failed)
- Frame rate on that laptop, before the redesign of 24 December (Intel Iris Xe, 1920 × 1080, all layers, 5×): 59.9 a second on average and 59 at worst over 20 s, with the camera at rest. The screen runs at 60. The new map draws more and has not been measured on a real graphics card

## Built and untested

- `Dockerfile` and `compose.yaml` (no Docker available)
- The GitHub Actions workflow (each command passes locally, the workflow has never run)
- Vercel, including range requests for the city map file
- Screen reader use (the automatic checks pass, nobody has listened to it)

## Partial

- Value of information: the base queue orders messages by urgency, not by how much they change a decision
- Zones: one cell size (10 m), and unmapped ground counts as open
- The technical report is shorter than the 8 to 10 pages the plan asked for

## Not done

- Clicking a building to see its damage, and a marker on the map where an aftershock hits
- Hindsight in the full simulator and public vehicle-routing instances (see the departures in `docs/preregistration.md`)
- A study with real operators
- The optional parts: decentralised planner, ROS 2 adapter
