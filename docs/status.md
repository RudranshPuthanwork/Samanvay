# SAMANVAY status

Updated at the end of session 0.1 (6 November 2026). Row-level evidence is in `docs/audit-v3.md`. The previous version of this file marked everything "Built & Tested"; that was not accurate.

Checks: `pytest` 24 passed, `check:design` passed, `typecheck` passed, `build` passed. `ruff`, `mypy` and `lint-imports` fail. `npm run lint` does not exist.

## Built and tested

- Hash-chained decision log, with tamper detection
- Same-seed replay determinism (no `replay` command yet)
- Radio graph and BFS connectivity
- A* search, regret ordering in the auction
- Workstream and shield import isolation
- Coordinate transforms (Python and TypeScript agree to 7 decimals at three cells)
- Mumbai PMTiles basemap, own map style, range requests for normal ranges
- Design gate, including file arguments and the uppercase and letter-spacing rules

## Built and untested

- WebGL frame rate on real hardware (only software GL was read)
- Dockerfile (Docker is not installed here)
- Intensity rings in the strategic view (not visible in the headless capture)

## Partial

- Truth/belief firewall (pytest passes, `lint-imports` fails, orchestrator reads truth)
- Scenario generator (synthetic map only), grammar parser, ESA formula, auction bids
- Computed reserve, relay placement, fact/value rule for two plans, shield checks, escalation manager
- After-action report, all console panels C1 to C5 and C7, Brief, Operate and Review stages
- Zone library, agent focus, log row to map, Operate scrubber, camera keys

## Stub (looks finished, no real logic)

- Foresight rollouts and TTI, the evaluation and registry, explanation fidelity test
- Ed25519 signing at mission end, `doctor`, comms queue, search tasks
- Ghost futures, building inspection, escalation preview, judge mode, families F2 to F4

## Broken

- Search and detection, VERIFY to DELIVER, energy and return, leases, plume and wind, scheduled events
- Shield overrides and operator command checks, CRN, explanation templates
- Targeted injection, no-fly polygon, operator override, `keygen`, simulation speed, multiple clients

## Not started

- Belief prior, candidate plan generation, mission confirmation, `replay`
- Event rows in the log, Pareto plot, VoI, task shedding, shockwave, WebGL fallback
- B3, USP study, robustness suite, CI, ADRs, and milestones M3 onward
