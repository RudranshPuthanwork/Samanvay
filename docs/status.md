# SAMANVAY status

Updated 23 December 2026, on branch `feat/m0-honest-mission`.

## Built and tested

- Simulated world: moving smoke, imperfect sensors, false alarms, batteries, radio drops, aftershocks, faults
- Five real zones and a practice grid (buildings, roads and water from OpenStreetMap, 10 m cells)
- Belief map that learns from every look, search sweeps and repeat sweeps
- Regret auction with schedules and battery reserve, relay placement, leases, base radio queue
- Foresight: every plan tried in the same 64 futures, paired comparison, fact, value and policy classes
- Safety shield over whole routes, escalation with a timed default, operator orders and closed zones
- Decision records with checked explanations, signed run log, `verify-log`, `replay`, `doctor`, `keygen`
- Console: Brief, Operate and Review, 3D map with real buildings, flat plate, escalation with the trade-off chart, look back while paused, light theme
- Import rules, strict typing, lint, design gate

## Built and untested

- Frame rate on a real graphics card (only software rendering was used)
- Windows (everything ran on Linux; the code avoids Linux-only calls)
- Dockerfile and `compose.yaml` (no Docker available)
- GitHub Actions workflow (each command passes locally, the workflow has never run)
- Screen reader use

## Partial

- Value of information: the base queue orders messages by urgency, not by how much they change a decision
- Map layers: no ghost futures, tethers fade or event marker yet
- Zones: one cell size (10 m), and unmapped ground counts as open

## Not started

- Coverage report, licence, contributing guide, ADRs for the original research decisions
- Compare, Walkthrough and Lab (M3)
- Website version (M4)
- Baselines, families F2 to F4, evaluation (M5)
- Case study (M6), report and release (M7)
