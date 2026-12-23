# SAMANVAY status

Updated 23 December 2026, on branch `feat/m0-honest-mission`.

## Built and tested

- Simulated world with four disasters: earthquake, flood, chemical fire, and an earthquake at night with weak radio
- Five real zones and a practice grid (buildings, roads and water from OpenStreetMap, 10 m cells)
- Belief map, search sweeps, checks of uncertain reports, regret auction, relay placement, leases, base radio queue
- Foresight: every plan tried in the same 64 futures, paired comparison, fact, value and policy classes, and the places where a plan loses an agent
- Safety shield over whole routes, escalation with a timed default, operator orders and closed zones
- Decision records with checked explanations, signed run log, `verify-log`, `replay`, `doctor`, `keygen`
- Console: Brief, Operate, Compare, Review, walkthrough, scenario lab, results, shared links, keyboard sheet, light theme
- New agent types declared as data, with the inspection crawler as the example
- Website version: the same Python in the browser, recorded missions on phones, the headers of `vercel.json` applied by the local test server
- Case study with eight figures that run the planner's code
- Evaluation: four baselines, two alternative rules for asking, targets written first, run registry, statistics, results view
- Technical report built from the registry
- Import rules, strict typing, lint, design gate, 9 browser tests with accessibility checks

## Built and untested

- Windows (everything ran on Linux; the code avoids Linux-only calls)
- Frame rate on a real graphics card (only software rendering was used)
- `Dockerfile` and `compose.yaml` (no Docker available)
- The GitHub Actions workflow (each command passes locally, the workflow has never run)
- Vercel, including range requests for the city map file, and the download of the browser runtime from the Pyodide CDN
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
