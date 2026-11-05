# SAMANVAY Phase 2: make it real and make it striking

Paste this into Antigravity. Phase 1 gave us a passing lint gate and a running shell. Review of the screenshots and SUMMARY.md found that it is thin, partly stubbed, and still looks generic. Fix that. The six bans from DESIGN.md still apply in full: no rounded corners, no purple or neon, no random words, no random SVGs or icons, no useless sidebars or pages, no three-card layouts.

## A. Honest functional audit first (before any new feature)

Run the system and walk the ten beats of spec §17 by hand. Write `docs/functional-audit.md` with one row per beat: **works / partial / stub / missing**, plus evidence (log lines, screenshot path, test name). Do not describe anything as working unless you ran it.

Check these known suspects and fix them:

1. The KPI "Expected aid" stays at 2.50 while the Foresight panel's current plan shows 2.50 then 2.53. The KPI must be the mean ESA of the current plan from the latest `Forecast`.
2. A `WEATHER_CHANGE` injection produced a `REASSIGN` decision. Decision kinds must correspond to real changes in task assignments or routes. If nothing changed, nothing is logged as a decision, only as an event with its origin.
3. Log text is raw (`Injected BATTERY_FAULT event: origin=operator_injected`). Replace it with the contrastive templates of spec §6.7.1, with the numbers, the runner-up and the FACT / VALUE / POLICY / SAFETY tag. Events and decisions are separate kinds of row.
4. The Foresight note reads "Statistically indistinguishable or current plan ... remains preferr…". Fix the wording and the truncation.
5. Three of five agents are not visible on the map in the screenshots. Show all five at all times.
6. A mission can be left idle indefinitely while the clock runs. Before a mission is confirmed, the simulation is paused and the clock shows `awaiting mission`.
7. Verify with a real test, not a claim: the typed mission produces a confirmed phase list, the auction assigns tasks, scouts search, a detection spawns VERIFY, a false alarm closes, a true detection spawns DELIVER, comms loss shows a lease countdown, an aftershock triggers a FACT switch, the wind shift produces a VALUE escalation with the Pareto dialog, and the shield refuses an operator command. Anything missing gets built.
8. Test coverage must match the spec: Hypothesis tests for shield invariants I1 to I6, auction feasibility, reserve monotonicity, the explanation fidelity test, replay determinism, and the 10-minute smoke mission. Six tests is not enough.
9. `evaluate` must really run S against B0, B1 and B2 on held-out seeds with paired confidence intervals and write `registry.jsonl`. No hard-coded numbers anywhere in the UI.
10. Remove claims in docs that are not true. The truth/belief firewall is an import-graph check, not "cryptographic". Delete the MIL-STD and NASA compliance claim unless you can cite the exact section that is followed. Fix the Devanagari spelling to समन्वय.

## B. Visual direction (replaces the flat plate look)

Concept: the map is the product. A real Mumbai district at night, seen at an angle, with the swarm's reasoning drawn on it. The interface around the map stays quiet, so the map carries the drama.

### B1. Real city, real 3D

- Use the real neighbourhood from spec §6.1.1: `origin_latlon` near 19.1075, 72.8370 (Vile Parle), 640 × 480 m, the same area the simulation grid covers. Promote the OSM import from Should to Must for this phase.
- Build time only (internet allowed): fetch roads, buildings and water with `osmnx` (already installed), cache to JSON, ship the cache. Optionally fetch building heights from Overture Maps (`pip install overturemaps`) and merge them. Where height or `building:levels` is missing, estimate from footprint area and say so in `docs/status.md`. Respect rate limits. **Do not scrape map tiles in bulk.** Use vector data only. Print `© OpenStreetMap contributors (ODbL)` on the map.
- Render with **deck.gl** (`@deck.gl/core`, `@deck.gl/layers`, `@deck.gl/geo-layers`, `@deck.gl/react`) as a new `DeckMapRenderer` behind the existing `MapRenderer` interface. No basemap tiles and no external services at runtime. Keep the Canvas 2D renderer as an instant fallback (a toggle labelled `2D plate`) in case WebGL fails on the demo laptop.
- Buildings are extruded footprints with flat, restrained shading in the existing survey palette. Collapsed buildings are lowered and recoloured to rubble. Roads are drawn by class (primary wider than residential). Water is flat. No glow, no bloom, no neon, no gradient fills. Lighting is a single soft directional light, nothing more.
- Camera: default pitched view with slow, user-controllable orbit. A `top` button gives a straight-down plan. On an escalation, the camera moves to frame the survivor and the options (600 ms, one easing curve), then returns when the operator answers.

### B2. Visuals that are the data (each must be driven by real state)

1. **Foresight ghost futures.** Draw the agent paths of the 64 rollouts of the current and candidate plans as thin 1 px lines at very low alpha, so the fan of possible futures is visible on the map. When one plan dominates, its fan tightens visually. This is the USP made visible.
2. **Belief as contour lines.** Use `d3-contour` (`npm i d3-contour d3-array`) to draw the belief map as survey-style isolines rather than a flat blur. Contours collapse as cells are scanned.
3. **Wind as a flow field.** Short thin particles advected by the simulation's real wind vector, 1 px, low alpha, so the plume's drift is legible. Particle count adapts to frame rate.
4. **Altitude as geometry.** Drones are drawn above ground with a vertical tether line and a ground shadow marker, so altitude bands are visible in 3D. Ground agents sit on the road.
5. **Trails with time-fade.** Each agent leaves a trail that fades over 20 seconds in a warm neutral, not a glow colour. Re-plan ghosts show the abandoned route.
6. **Radio topology.** Links as arcs between nodes with width by link margin. A broken link snaps to a dashed `safety` line. A silent agent shows its lease as a shrinking ring on the ground.
7. **Damage and plume.** Damage classes show as building height and tone. The plume is a flat translucent polygon with a dashed forecast boundary that grows with the wind.
8. **Event shockwave.** An aftershock expands a square-edged wave from the real epicentre across the real intensity field, then leaves its new rubble.
9. **Replay.** In Review, a time scrubber carries tick marks for every decision. Dragging it replays the run exactly from the signed log.

Everything above must read from live `TICK`, `FORECAST` and `DECISION` messages. Nothing is hand-animated for effect. A visual that does not encode state is deleted.

### B3. Typography and chrome fixes

- Section labels (Agent roster, Foresight, Decision log, Comms queue, Inject event) are **sentence case**, Plex Sans 500 at 12 to 14 px, `letter-spacing` 0 to 0.01em. Remove all uppercase and wide tracking. Add `text-transform: uppercase` and any letter-spacing above 0.01em to `slop-check.mjs`.
- Plex Mono is for numerals, identifiers, hashes and coordinates only. Labels and prose are Plex Sans.
- Fix `(c)` to the real © character. Remove every truncated string ("preferr…"). Wrap or resize instead.
- Check for a blue edge glow or vignette around the viewport in the screenshots. If it exists in CSS, remove it and add the pattern to the lint gate.
- Spacing hierarchy: make the map take more of the width in Operate (about 68%) and make the right zone a quieter column. Fewer boxes, more rules.

## C. Three real stages (not a sidebar)

A one-line stage switch in the header: **Brief, Operate, Review.** Each is justified by spec §19, and each must have real content and be fully built.

- **Brief.** Scenario and seed selection, a map preview of the real district with the agent roster and their capabilities, the commander's policy (triage weights, acceptable agent-loss risk, P1 failure floor, optional exchange rate with the preset cautious / balanced / aggressive), the mission field with the parsed phase list shown for confirmation. Policy changes are logged as signed decisions.
- **Operate.** The live console with the new map, the Foresight panel, the decision log, the comms queue, the injection row and the escalation dialog with the Pareto plot.
- **Review.** The after-action report with the replay scrubber, the decision table with explanations, the escalation history, the shield interventions, `verify-log` status with the hash chain shown as a visible sequence, and the **evidence view**: S against B0, B1, B2 on held-out families with paired intervals, escalation precision, agent losses, and any row where we lose.

No other pages. No settings page. No navigation beyond the stage switch.

## D. Dependencies

Install these yourself and report versions: `deck.gl` packages (8.9 or newer or the current 9.x), `d3-contour`, `d3-array`. Python build-time only: `overturemaps` (optional). Tell me in a "Needed from you" list if anything needs a manual download or a browser WebGL setting. Pin everything. Confirm after the change that the built app still makes **no external requests at runtime** with Wi-Fi off.

## E. Order of work

1. Section A audit and fixes, with tests. Show me `docs/functional-audit.md`.
2. Real OSM district and DeckMapRenderer with the 2D fallback.
3. Ghost futures, contour belief, wind field, tethers, trails, radio arcs.
4. Brief and Review stages.
5. Evidence view backed by a real `evaluate` run.
6. Update `DESIGN.md`, `slop-check.mjs`, `docs/status.md`. Report, per item, built / tested / partial.

Show me a screenshot after step 2 and step 3 before continuing. I will review them by eye and tell you what to change.
