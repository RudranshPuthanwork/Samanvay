# SAMANVAY Phase 3: all of Mumbai, interactive, and more striking

Paste this into Antigravity. The six bans in DESIGN.md still apply (no rounded corners, no purple or neon, no random words, no random SVGs or icons, no useless sidebars or pages, no three-card layouts). So do the Phase 2 requirements that are not finished yet. Print which Phase 2 items are done, partial or open, with evidence, before starting.

Thank you for the WebSocket and escalation fixes. Two things to verify from that change: (1) commander policy presets now travel as a real `POLICY_SET` message that is logged as a decision record, not through any event injection; (2) decision kinds in the log match the schema exactly (`SHIELD_OVERRIDE`, not `SHIELD_REFUSAL`, unless you bump the schema version and update the tests).

## 1. Scope decision: Mumbai-wide map, locally scoped swarm

The map must cover all of Mumbai. The simulation must **not** run over all of Mumbai. Reasons, stated so the docs and the pitch stay honest: the spec's grid is 64 × 48 cells, radios reach 150 to 600 m, and the A*, relay placement and Bayesian search are designed for a district-sized area. Stretching that to a 40 km city would make every one of those meaningless. So the product becomes:

1. **Strategic view (whole Mumbai).** An offline basemap of the full city. A simulated earthquake intensity field is drawn over it (same formula as spec §6.1.3 with a city-scale decay length, declared as a scenario `ASSUMPTION`). Labelled `simulated` on screen. Districts are ranked by estimated damage exposure so the operator can see where to deploy.
2. **Operating zone.** The operator picks a zone, which is a 64 × 48 grid at a chosen cell size (10, 15 or 20 m, so 640 × 480 m up to 1.28 km × 0.96 km). The camera flies in and the whole existing simulation runs on that zone exactly as built.
3. **Zone library.** Pre-cache at least five zones that work offline: Vile Parle West (near DJSCE, the default), Andheri, Bandra, Dharavi, and Colaba. Each zone is a cached OSM-derived scenario (roads, buildings with heights where available, water). Picking a location that is **not** cached is allowed only when the network is available, shows `generating from OpenStreetMap` with a real progress state, and is disabled with the reason `offline: zone not cached` otherwise.

## 2. Dependencies (install, pin, and report in a "Needed from you" list for anything manual)

- npm: `maplibre-gl`, `react-map-gl`, `@deck.gl/maplibre` (MapLibreOverlay, used in interleaved mode so that deck.gl layers and map buildings occlude each other correctly), `pmtiles`. Keep the deck.gl packages already installed.
- Build tool: the `pmtiles` command-line program (a single binary from the Protomaps releases page for Windows). If you cannot install it, tell me exactly what to download and where to put it.
- Python (already present): `pyproj` for the metric projection between the simulation grid and longitude/latitude (use UTM zone 43N, EPSG:32643, for Mumbai).

## 3. Offline whole-city basemap

1. Build time, internet allowed: extract Mumbai from the Protomaps daily build into one local file with `pmtiles extract <source>.pmtiles mumbai.pmtiles --bbox=<west>,<south>,<east>,<north>`. Determine the bounding box from the OSM boundary of Mumbai (island city plus suburbs). For a sanity check, it should be roughly 72.76, 18.88 to 73.02, 19.32; adjust to the real boundary. Check the resulting file size and report it. If it is larger than about 300 MB, limit the maximum zoom (for example `--maxzoom=14`) and tell me the trade-off.
2. Serve `mumbai.pmtiles` from the same FastAPI process, bound to 127.0.0.1. PMTiles is read in the browser with HTTP range requests, so **verify that the route supports range requests** and implement a range-capable route if it does not. Confirm in the network panel that tiles load from 127.0.0.1 only.
3. Write our own MapLibre style from the DESIGN.md tokens. Do not use a stock theme. Ground, water, roads by class (hairline widths), landuse as a one-step tonal shift, buildings as `fill-extrusion` from zoom 15 with a flat muted colour. **No text layers and no icon layers in the style**, so no glyph or sprite files are needed offline. Orientation labels (Bandra, Andheri, Colaba, and so on) are drawn by a deck.gl `TextLayer` in IBM Plex Sans 12 px using place names cached from OSM.
4. Outside the active operating zone, the city is dimmed by a flat tonal step so the zone reads as the focus. The zone boundary is a 1 px rectangle with corner ticks and a scale bar. No glow.
5. Attribution `© OpenStreetMap contributors (ODbL)` and the Protomaps attribution as required, in the lower-left, 12 px.

## 4. One coordinate system

Simulation cell ↔ metric UTM ↔ longitude/latitude must go through a single tested transform module. Add tests: the corners of a zone round-trip within 1 cm, and a drone placed at a cell centre appears over the correct building footprint. The deck.gl swarm layers (agents, routes, trails, ghost futures, belief contours, radio arcs, plume) and the zone's detailed extruded buildings use lon/lat from that module.

## 5. Interactivity (every item must be wired to the real system, not faked)

The map is the control surface. Keep the existing text controls, but most actions move onto the map.

1. **Zone picker.** In Brief and in the strategic view: hover shows the zone rectangle under the cursor, click selects it, the camera flies in (700 ms, one easing curve). Show the zone's damage-exposure estimate and whether it is cached.
2. **Epicentre placement.** Click to set or drag to move the epicentre in the strategic view. The intensity field and damage ranking update live, using the seeded scenario generator.
3. **Targeted event injection.** Choose an event (Aftershock, Detection, Comms loss, Battery fault, Agent failure, Weather change) and then click the map location or the agent it applies to. A crosshair cursor and a one-line hint show the pending action; Esc cancels. The server receives the position and records the event with `origin: operator_injected`.
4. **Agent focus.** Click an agent on the map or a row in the roster to select it. The route, lease, battery to reserve, task queue and link path to base are highlighted, and a `Follow` toggle makes the camera track it.
5. **Inspect.** Click a building to see its damage class, collapse probability and belief mass. Click a survivor marker for urgency, posterior, and the task attached to it. Hover shows a flat readout in Plex Mono with no tooltip bubble.
6. **Draw a no-fly polygon.** The operator can draw a polygon on the map. It is sent as a geofence change through the shield (invariant I3) and logged as a `POLICY` or `SAFETY` decision. A shield refusal appears in the log with the reason.
7. **Operator override with consequences.** Right-click a task and choose `assign to` an agent. The command passes through the shield. If it is unsafe, it is refused and logged, as in the demo script.
8. **Escalation preview.** In the escalation dialog, hovering or focusing an option previews that plan's routes and its ghost futures on the map, and the camera frames the affected area. Choosing an option logs the operator decision with response time.
9. **Log row to map.** Clicking a decision row highlights the affected agents and tasks, and moves the camera to them.
10. **Time scrubber in Operate.** Pause, then drag back through the last five minutes of the current run to review it, and resume live. Replays use the signed log, not a second simulation.
11. **Camera presets and controls.** `Plan`, `Oblique`, `Follow agent`, `Frame all`. Orbit by drag, pan by drag, zoom by wheel, tilt by right-drag. Keyboard: Space to pause, 1 to 5 for speed, F to follow, Esc to cancel an action, and arrow keys for the escalation options.
12. **Layer controls.** Layers have on and off plus an opacity control for Belief and Ghost futures. Text controls only.

## 6. Visual direction (stronger, still no neon and no decoration)

Everything in Phase 2 section B2 still stands (ghost futures, belief contours, wind particles, altitude tethers, fading trails, radio arcs, event shockwave). In addition:

- Night-time palette taken from the DESIGN.md tokens, with one directional light and flat shading. No bloom, no glow, no gradient fills, no neon trails. Trails fade by alpha in a warm neutral.
- Camera choreography: a slow establishing move when a zone is entered, a flight to the survivor on an escalation, and a return to the previous camera when the operator answers. One easing curve for all moves.
- Dim and focus: the zone and active agents are at full contrast, the rest of Mumbai is a quiet backdrop.
- Level of detail: building extrusions only inside the zone and at zoom 15 and above in the basemap, so the full city stays smooth.
- Section labels in sentence case (Phase 2 B3 still applies). Plex Mono for numbers and identifiers only.
- Keep the Canvas 2D renderer as a one-click fallback (`2D plate`) for machines where WebGL fails. It shows the active zone only.

## 7. Performance and resilience

- Target 60 fps in Operate on this laptop at 1920 × 1080 with the zone, 64 ghost futures and wind particles on. If it drops below 30 fps, reduce particle and ghost-future counts automatically and say so in the status line.
- No external network request at runtime with Wi-Fi off, in Strategic, Brief, Operate and Review. Verify and report.
- If WebGL context is lost, switch to the 2D plate without losing the mission.
- Do not run `serve` or `dev` in the foreground. Use a background terminal, timeouts on every command and network call, and logs for slow jobs (as agreed earlier).

## 8. Acceptance (report each as pass or fail with evidence)

- [ ] Strategic view shows all of Mumbai from the local `mumbai.pmtiles`, with the Wi-Fi off
- [ ] Five zones work offline, and an uncached zone is refused offline with a stated reason
- [ ] Zone picker, epicentre placement, targeted injection, agent focus, building inspection, no-fly drawing, operator override, escalation preview, log-row-to-map and time scrubber all work, each exercised and logged
- [ ] The coordinate transform tests pass
- [ ] `check:design` passes, including no uppercase tracking, no gradients, no rounded corners, no neon
- [ ] A frame-rate reading in Operate is reported for the three zones
- [ ] `docs/status.md` and `docs/functional-audit.md` updated: built, tested, partial, not started

Show me a screenshot of the strategic view and one of the Operate view in a cached zone before the final report. I will review them by eye.
