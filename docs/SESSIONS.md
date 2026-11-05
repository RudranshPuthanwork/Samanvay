# SAMANVAY: Claude Code sessions

`docs/PLAN.md` has eight milestones. This file splits them into 29 sessions (plus 2 optional), each sized to fit in one Claude Code context window, with the model to use and the prompt to paste.

## How to run any session

```powershell
cd D:\Samanvay
claude
```

1. Type `/model` and pick the model named for the session. Press Shift+Tab until the mode shows plan mode.
2. Paste the session prompt. Read the plan Claude shows, correct it, approve it.
3. Review the result. Run `/clear` (or open a new `claude` window) before the next session. Continuity comes from `docs/HANDOFF.md` and `docs/status.md`, which every session reads at the start and rewrites at the end (the session protocol is in `CLAUDE.md`, so the prompts below do not repeat it).
4. Push to GitHub yourself when you are happy. Claude Code never pushes or deploys without asking.

**Model rule.** Opus for work that touches many modules at once, correctness-critical logic, statistics, the Python-in-browser runtime, and research writing. Sonnet for scoped implementation against an existing contract: UI wiring, layers, tests of known behaviour, docs, configuration. **Switch rule:** if Sonnet fails the same fix twice, `/model opus` for that fix, then switch back. This split comes from published comparisons that recommend the larger model for architecture and multi-file changes and the smaller one for well-scoped, high-volume work; treat it as a sensible default, not a measured fact about your repo.

**Re-plan checkpoint.** The boundaries from session 0.2 onward depend on what the audit in 0.1 finds. After 0.1, paste me the audit summary and I will adjust the sessions that follow.

## Overview

| Session | Model | What | Needs you |
|---|---|---|---|
| **M0 Audit and stabilise** | | | |
| 0.1 | Opus | Housekeeping and the full audit (read, run, report) | Install Claude Code, commit a snapshot |
| 0.2 | Opus | Fix backend and logic defects found | |
| 0.3 | Sonnet | Fix front-end defects; close M0 | Look at screens |
| **M1 Engineering foundation** | | | |
| 1.1 | Sonnet | Repo layout, typing, lint, Docker, task runner | |
| 1.2 | Opus | Real test suite, and fix the bugs it finds | |
| 1.3 | Sonnet | Vitest, GitHub Actions CI, coverage, ADRs, repo files; close M1 | Create GitHub repo |
| **M2 Console complete** | | | |
| 2.1 | Opus | Zone data pipeline, coordinate transform, five cached zones | Internet for OSM |
| 2.2 | Opus | Mumbai PMTiles basemap, MapLibre and deck.gl renderer, 2D fallback | `pmtiles` CLI download |
| 2.3 | Opus | Swarm data payloads, ghost futures, belief contours | |
| 2.4 | Sonnet | Wind field, tethers, trails, radio arcs, shockwave, camera moves | |
| 2.5 | Opus | Interaction backend: geofence, override, scrubber, targeted events | |
| 2.6 | Sonnet | Interaction front end on the map | |
| 2.7 | Sonnet | Brief and Review stages, typography, accessibility, states; close M2 | Look at screens |
| **M3 Compare, Walkthrough, Lab** | | | |
| 3.1 | Opus | Compare mode | |
| 3.2 | Sonnet | Walkthrough mode | |
| 3.3 | Opus | Lab backend: scenario editing, plugin interface, fleet builder | |
| 3.4 | Sonnet | Lab front end; close M3 | |
| **M4 Browser runtime and Vercel** | | | |
| 4.1 | Opus | Python in the browser (Pyodide worker), transport abstraction | |
| 4.2 | Sonnet | Replay mode, deep links, phone layout, in-browser log verify | |
| 4.3 | Sonnet (Opus if CSP or WASM trouble) | Vercel deployment, map hosting, CSP, smoke tests; close M4 | Vercel and storage accounts |
| **M5 Evaluation** | | | |
| 5.1 | Opus | Scenario families, baselines, protocol, preregistration | |
| 5.2 | Opus | Held-out runs, USP study, robustness, misspecification, statistics | Long background runs |
| 5.3 | Sonnet | Results surface, CSV export; close M5 | |
| **M6 Case study** | | | |
| 6.1 | Opus | Article text and figure contracts | |
| 6.2 | Sonnet | Figures 1 to 4 | |
| 6.3 | Sonnet | Figures 5 to 8, page layout; close M6 | |
| **M7 Report and release** | | | |
| 7.1 | Opus | Technical report with verified citations | |
| 7.2 | Sonnet | README, repo hygiene, accessibility pass, final screenshots | |
| 7.3 | Opus | Final audit, definition of done, v1.0.0 | Approve release |
| **Optional, ask first** | | | |
| 8.1 | Opus | Decentralised planner (CBBA) | |
| 8.2 | Opus | ROS 2 adapter with PX4 simulation | WSL2 setup |

Sessions inside a milestone run in order. Do not skip ahead: 2.3 needs 2.2, 2.6 needs 2.5, 3.4 needs 3.3, 4.2 and 4.3 need 4.1, 5.3 needs 5.2, 6.2 and 6.3 need 6.1 and 4.1.

---

## M0: audit and stabilise

### 0.1 (Opus): housekeeping and audit

```
Session 0.1. Read docs/PLAN.md section 1, the spec, DESIGN.md, docs/phase2.md and docs/phase3.md. This session changes almost no feature code.

Housekeeping first: (a) fold any rules from .agents/rules/ into DESIGN.md and CLAUDE.md, then delete .agents/; (b) make scripts/slop-check.mjs accept file paths as arguments and check only those files, keeping the full-repo mode, so the edit hook in .claude/hooks/check-edit.mjs works; (c) add a .gitignore covering .venv, node_modules, dist, logs, *.pmtiles, .env and recorded runs over a few MB; (d) add the uppercase and letter-spacing rules from docs/phase2.md B3 to slop-check.

Then the audit. Read the whole repository. Run every CLI command (serve and the web build in the background), the tests, the build and the design gate. Walk the ten beats of spec section 17 by hand in the running app. Write docs/audit-v3.md: one row per spec item (W0 to W6, C1 to C7) and per Phase 2 and Phase 3 item, with status works / partial / stub / missing / broken, the evidence (test name, command output, log lines), and the fix needed. Pay particular attention to: KPI values that do not follow Foresight, decision kinds that do not match real state changes, raw enum text in the log, the simulation running before any mission is confirmed, agents not visible, claims in docs that are not true (firewall called cryptographic, MIL-STD claims), and the Devanagari spelling (समन्वय).

Do not fix anything large. End with a one-page summary of the audit ordered by severity, and propose which items belong to session 0.2 (backend) and 0.3 (front end).
```

### 0.2 (Opus): backend fixes

```
Session 0.2. Read docs/audit-v3.md and fix every backend and logic item it lists as broken, stub or partial. Work in order of severity.

Rules: a KPI shown in the UI must come from the latest Forecast or the sim state, not constants. A DecisionRecord is only emitted when assignments or routes actually change; plain events are logged as events with their origin. Explanations come from the spec 6.7.1 templates (numbers, runner-up, FACT / VALUE / POLICY / SAFETY tag) and pass the fidelity test. The simulation stays paused until a mission is confirmed. Decision kinds match the frozen schema exactly. Anything outside the audit goes to HANDOFF.md under Found, not fixed.

For every fix, add or update a test that fails before the fix and passes after. When all items are done, re-run the audit table, update statuses with evidence, and list what remains.
```

### 0.3 (Sonnet): front-end fixes, close M0

```
Session 0.3. Read docs/audit-v3.md and fix every front-end item it lists. Include: sentence-case labels (no uppercase, no letter-spacing above 0.01em), Plex Mono only for numerals and identifiers, no truncated strings, the real copyright symbol, all five agents visible on the map, factual empty / offline / error states, the paused pre-mission state (clock shows "awaiting mission"), and any blue edge glow or vignette in the CSS (remove it and add the pattern to slop-check).

Then run the milestone-report skill for M0 and stop. Exit criterion from docs/PLAN.md section 1: every existing feature works end to end on the demo script, tests pass, design gate passes.
```

---

## M1: engineering foundation

### 1.1 (Sonnet): layout, typing, lint, Docker

```
Session 1.1. Read docs/PLAN.md section 4. Do the structural work only; no new features.

Move to the layout in section 4 (samanvay/, web/, paper/, docs/, docs/adr/, scripts/, tests/, bench/) using git mv, fixing imports, paths, scripts, the Vite config and CLAUDE.md commands as you go. Run the tests and build after each move. Make mypy --strict clean on core, w2, w4 and w5; ruff check and format clean; TypeScript strict with ESLint and Prettier, no unexplained any. Add a Dockerfile and docker compose file so one command starts local full mode on 127.0.0.1, and a justfile (or Makefile) with targets for install, test, lint, build, serve, evaluate. Verify the import-linter contracts still pass.

If a move would break something you cannot fix, stop and ask. Update CLAUDE.md commands.
```

### 1.2 (Opus): the real test suite

```
Session 1.2. Read docs/PLAN.md section 4 (Tests), spec sections 5.4, 6.6.1, 6.7.2, 10.6 and 13.2.

Write the tests the spec requires, designed to catch real bugs: Hypothesis property tests for shield invariants I1 to I6 over random maps, routes and hazard fields (the shield must never approve a route into h >= 0.5); the auction never assigns an incapable agent and respects battery reserve; reserve computation is monotone in distance; schema validation of every message type; the truth/belief firewall (import-linter contract and an import-graph pytest); explanation fidelity over 1,000 generated records; replay determinism (identical log digest); hash-chain tamper detection and Ed25519 verification; lease expiry and reconciliation; the 10-minute smoke mission on F1_s0001 with schema and invariant checks.

Whenever a test finds a real bug, fix the code, keep the test, and list the bug in docs/milestones/M1-bugs.md. Report the coverage per package.
```

### 1.3 (Sonnet): CI, Vitest, repo files, close M1

```
Session 1.3. Read docs/PLAN.md section 4. Add: Vitest unit tests for message reducers, coordinate and deep-link helpers as they exist; a GitHub Actions workflow (lint, mypy, pytest with coverage, design gate, typecheck, build, smoke mission) and a separate end-to-end job using Playwright that runs only in CI (a skeleton test that loads the app and checks the connection state); a coverage report with a stated target (85 percent on core, w2, w4, w5, w6); ADRs in docs/adr/ for RD-1 to RD-8 from spec section 3 plus the hosting, licence and map-stack decisions (leave Vercel and Pyodide ADRs as stubs marked "decided, details in M4"); LICENSE (propose MIT or Apache-2.0 and explain the choice in an ADR, noting the ODbL data attribution); CONTRIBUTING.md, CHANGELOG.md, CITATION.cff.

Then run the milestone-report skill for M1 and stop. I will create the GitHub repository and push before you start M2.
```

---

## M2: console complete

### 2.1 (Opus): zone data and coordinates

```
Session 2.1. Read docs/phase3.md sections 1, 2 and 4, and spec section 6.1.1.

Build one tested coordinate module: simulation cell <-> UTM 43N metres <-> longitude/latitude (pyproj). Tests: zone corners round-trip within 1 cm; a cell centre lands on the right footprint.

Build the build-time zone pipeline with osmnx (timeouts, retries, caching, progress logging, run in the background with a log under logs/): roads by class, buildings with heights (use building:levels or height tags; estimate from footprint area otherwise and record which were estimated), water, rasterised to the 64 x 48 grid at 10, 15 and 20 m cell sizes. Produce cached zone files for Vile Parle West (default, near 19.1075, 72.8370), Andheri, Bandra, Dharavi and Colaba, each validated against the ScenarioManifest schema. Ship the caches (check sizes; they must be small enough for git). Add the offline zone-library API and the refusal states for uncached zones.

Overpass can be slow: do not run it in the foreground. Report each zone's size, building count and share of estimated heights.
```

### 2.2 (Opus): Mumbai basemap and renderer

```
Session 2.2. Read docs/phase3.md section 3 and docs/phase2.md B1. Needed from the owner: the pmtiles CLI binary (tell me exactly where to download it and where to put it) and internet for the extract.

Install maplibre-gl, react-map-gl, @deck.gl/maplibre, pmtiles and the deck.gl packages. Extract Mumbai to mumbai.pmtiles with pmtiles extract (find the real bbox from the OSM boundary; sanity range about 72.76, 18.88 to 73.02, 19.32); report the file size and trim max zoom if it is over about 300 MB. Serve it from FastAPI with verified HTTP range support. Write our own MapLibre style from the DESIGN.md tokens (no text or icon layers, so no glyph or sprite files). Implement DeckMapRenderer behind the existing MapRenderer interface with MapLibreOverlay in interleaved mode, extruded buildings for the active zone, orientation labels via TextLayer in IBM Plex Sans, the dimmed city outside the zone, the zone rectangle with corner ticks and scale bar, attribution, and the camera presets. Keep the Canvas 2D renderer as the one-click 2D plate fallback and switch to it automatically if WebGL context is lost.

Verify with Wi-Fi off that nothing requests an external host. Report frame rate at 1920 x 1080 in Strategic and in a zone.
```

### 2.3 (Opus): swarm payloads and core layers

```
Session 2.3. Read docs/phase2.md B2 items 1 and 2, spec sections 6.5 and 8.3.

Define the message payloads that expose what the visuals need, versioned in the frozen schemas: per-candidate rollout path samples from Foresight (a capped, down-sampled subset of the 64 futures), the belief grid, wind vector, agent altitude bands, lease state. Keep message sizes bounded and measure them.

Then implement two deck.gl layers driven only by that data: ghost futures (thin low-alpha paths of the current and candidate plans; the fan visibly tightens when one plan dominates) and belief contours (d3-contour isolines that collapse as cells are scanned). Add tests for the payload builders and the contour generation. Report message sizes and frame rate with both layers on.
```

### 2.4 (Sonnet): remaining visual layers

```
Session 2.4. Read docs/phase2.md B2 items 3 to 8 and B3, docs/phase3.md section 6. Using the payloads from 2.3, implement: wind flow particles (1 px, low alpha, advected by the real wind vector, count adapts to frame rate), altitude tethers and ground shadow markers for drones, time-fading trails in a warm neutral (no glow), radio-link arcs with width by link margin and dashed safety colour when broken, the lease ring on silent agents, plume polygon with dashed forecast boundary, damage as building height and tone, the square-edged event shockwave from the real epicentre, and the camera choreography (establishing move on zone entry, flight to the survivor on escalation, return on answer, one easing curve).

Every layer reads live state; delete anything that does not encode state. Respect prefers-reduced-motion. Run slop-check. Report frame rate with all layers on and the automatic degradation behaviour.
```

### 2.5 (Opus): interaction backend

```
Session 2.5. Read docs/phase3.md section 5 and spec sections 5.3.8, 6.6.1, 6.6.2, 6.7.3.

Build the server side of the interactions as new or extended message types (schema version bump with tests): targeted event injection with a position or agent id and origin recorded; operator geofence polygons that go through shield invariant I3 and are logged; operator task override (assign to agent) that passes through the shield and is refused with a logged reason when unsafe; epicentre placement and the strategic intensity field with district damage ranking (city-scale decay length declared as an ASSUMPTION constant, labelled simulated); a time-scrubber API that reconstructs past state from the signed log without a second simulation; inspect queries for a building and a survivor (damage class, collapse probability, belief mass, posterior, attached task).

Property-test the shield with operator polygons and overrides. No front-end work except mock fixtures.
```

### 2.6 (Sonnet): interaction front end

```
Session 2.6. Read docs/phase3.md section 5. Wire the map to the backend from 2.5: zone picker (hover rectangle, click to select, fly-in), epicentre placement, targeted injection (choose event, then click the map or an agent; crosshair and a one-line hint; Esc cancels), agent focus with Follow, building and survivor inspect readouts (flat readout in Plex Mono, no bubble with a tail), no-fly polygon drawing, right-click task override with the refusal shown in the log, escalation option preview (hover or focus shows that plan's routes and ghost futures and frames the camera), log row to map, time scrubber in Operate, camera presets, and keyboard shortcuts (Space, 1 to 5, F, Esc, arrow keys, ? opens a text shortcut sheet).

Everything wired to real messages; no faked state. Add Vitest tests for the reducers and input state machine. Run slop-check and the build.
```

### 2.7 (Sonnet): Brief, Review, polish, close M2

```
Session 2.7. Read docs/PLAN.md sections 2.1, 2.5 and 8, docs/phase2.md section C, spec sections 19.1 and 19.2.

Build the Brief stage (scenario and seed, zone preview, agent roster and capabilities, commander policy with presets and the optional exchange rate sent as a real POLICY_SET message logged as a decision, mission field with the phase list shown for confirmation) and the Review stage (after-action report, replay scrubber, decision table with explanations, escalation history, shield interventions, hash chain shown as a visible sequence with verify-log status, evidence view reading registry.jsonl and showing "not yet measured" where empty). The stage switch is a single header control, not a sidebar.

Then the polish pass: loading, empty, error, offline and disconnected states as plain facts; error boundaries per panel; WCAG 2.1 AA (contrast, keyboard, visible square focus, labels, reduced motion); light theme contrast. Run the design-reviewer and evidence-auditor subagents and fix must-fix items, then the milestone-report skill for M2 and stop. Include screenshots at 1920 x 1080 and 1366 x 768 if a screenshot tool exists; otherwise list the exact views for me to check.
```

---

## M3: compare, walkthrough, lab

### 3.1 (Opus): compare mode

```
Session 3.1. Read docs/PLAN.md section 2.2 and spec section 10.2. Build Compare mode: two independent engine instances run the same scenario, seed and injected-event list (events are applied by sim time to both), with one shared clock and synchronised cameras. Baselines B0, B1, B2 selectable (B3 only if OR-Tools is available locally; say so in the UI when it is not). Live counters per side (expected aid, survivors aided, P1 failures, duplicated work, agent losses, escalations). A divergence strip finds the first decision where the runs differ and lets the user click through to it on both sides. Determinism tests: identical seeds and events give identical results on both sides when the policy is the same.

Backend and a minimal view only; polish comes later. Keep CPU use sane and measure frame rate and tick rate with both engines running.
```

### 3.2 (Sonnet): walkthrough mode

```
Session 3.2. Read docs/PLAN.md section 2.3 and spec section 17. Build Walkthrough mode: ten steps matching the demo beats, each with one or two plain sentences of caption, the camera framing, Next and Back, and a marker that the event was injected for the walkthrough. Every response must be computed live by the real system; no scripted outcomes. The visitor can leave at any step and keep operating. Captions use only spec terms, no marketing language. Keyboard operable. Add a test that runs the whole walkthrough headlessly against the engine and checks each beat's expected state transition (false alarm closed, lease held, FACT switch, VALUE escalation, shield refusal).
```

### 3.3 (Opus): lab backend

```
Session 3.3. Read docs/PLAN.md section 2.4 and spec section 5.5. Implement: the AgentTypeSpec and TaskTypeSpec plugin protocols exactly as specified and the inspection_crawler example (about 40 lines) that receives tasks it is capable of with zero planner changes (test this); scenario editing operations (set epicentre, paint rubble, water and no-fly cells, place hidden survivors with urgency marked as ground truth and lab-only, set wind, schedule events) producing a ScenarioManifest validated by the same schema, with save and load; fleet roster editing with validation (capabilities, traversable classes, endurance, radio range). Plugins load from validated declarative JSON, never from arbitrary code. Add tests, including a Hypothesis test that random valid scenarios generate and run without exceptions.
```

### 3.4 (Sonnet): lab front end, close M3

```
Session 3.4. Build the Lab UI for the backend from 3.3: scenario editor on the map (paint tools as text controls, no icons), survivors shown only in lab mode and clearly labelled as ground truth, wind and event scheduling, fleet builder form with the crawler example, save and load. Compare, Walkthrough and Lab are reached from the single header stage control or a text menu, no sidebar. Run design-reviewer and evidence-auditor, fix must-fix items, then the milestone-report skill for M3 and stop.
```

---

## M4: browser runtime and Vercel

### 4.1 (Opus): Python in the browser

```
Session 4.1. Read docs/PLAN.md section 3 items 2 and 5. The hosted version cannot run FastAPI, so the same Python package runs in a Web Worker with Pyodide.

First verify, against the current stable Pyodide release's package list, that numpy, scipy, pydantic, pydantic_core, cryptography, shapely and pyproj are available at versions compatible with our lock file; ortools is not, so B3 is local-only. Pin one release in an ADR (CDN versus self-hosting only the needed packages; measure each download size).

Replace the WebSocket transport with a transport interface carrying the same message types: WebSocket transport (local) and Worker transport (hosted). The UI must not know which is active. Handle boot with real progress (megabytes loaded), and failure with automatic fallback to Replay mode. Measure rollout speed in the worker; if too slow, lower N in browser mode and show N in the Foresight panel. Run the deterministic smoke mission in the worker and compare its log digest with the native run (they should match, or the difference must be explained).

Build and run the worker in a browser through the app (dev server in the background). Report boot time, download size and tick rate.
```

### 4.2 (Sonnet): replay, deep links, phones

```
Session 4.2. Read docs/PLAN.md section 3 items 3, 4 and 6. Build Replay mode (pre-recorded signed runs played back from decision logs, with verify-log running in the browser and the chain shown), record the demo-beat runs with the CLI (keep each file small; report sizes), deep links that encode surface, zone, scenario, seed, speed and the injected-event list so a run reproduces exactly (round-trip tests), and the phone layout (read-only Replay with map and decision log, plain statement that operating the swarm needs a desktop screen). Add tests for deep-link encoding and replay verification.
```

### 4.3 (Sonnet; Opus if CSP or WebAssembly issues take more than two attempts): Vercel

```
Session 4.3. Read docs/PLAN.md section 3 item 5. Needed from the owner: a GitHub repository with the code pushed, a Vercel account, and storage for the map file (Vercel Blob or Cloudflare R2). Give exact steps in a Needed from you list and wait for them.

Do: vercel.json (Vite framework, build command, output directory, SPA rewrites for /app, /case-study and deep links that exclude static asset paths, immutable cache headers for hashed assets, a content security policy limited to the origins actually used, including what Pyodide and WebAssembly need; test it against the production build, not the dev server). Upload mumbai.pmtiles to the chosen storage and verify HTTP range requests and CORS with a real request before deciding; record the decision in an ADR. Wire the hosted build to the Worker transport and the storage URL through build-time environment variables. Preview deployments on pull requests first. Production only after I approve. Add the end-to-end smoke test (app loads, worker boots, a mission runs, replay works, tiles load) running against a deployed URL in CI.

Do not run any vercel command or push without asking. Then the milestone-report skill for M4 and stop. Exit criterion: the production URL runs the real system in a fresh browser profile.
```

---

## M5: evaluation

### 5.1 (Opus): families, baselines, protocol

```
Session 5.1. Read docs/PLAN.md section 5 and spec sections 6.1.6, 7.3 and 10. Implement scenario families F1 to F4 (F2 flood, F3 industrial fire, F4 night and degraded comms), baselines B0, B1, B2 and B3 (OR-Tools prize-collecting routing with a 1 s limit, local only), the E-thr and E-util escalation variants for the USP study, the paired-by-seed runner, the registry (scenario, seed, policy, metric, value, commit), and the evaluation freeze check (registry rejects held-out runs from any commit other than the eval-freeze tag).

Tune only on F1 seeds 0 to 49. Then write docs/preregistration.md containing every target from the spec (and any you add), commit it, and create the eval-freeze git tag. Stop there: do not run held-out seeds in this session. Test the runner on a handful of seeds and verify paired statistics code against known values (bootstrap interval and Wilcoxon with Holm correction on synthetic data).
```

### 5.2 (Opus): held-out runs and studies

```
Session 5.2. Start from the eval-freeze tag; do not change planner code. Run in the background with logs under logs/ and resumable output: held-out F1 (seeds 1000 to 1099) and F2 to F4 (seeds 2000 to 2099) for S and every baseline; the USP study with cautious, balanced and aggressive operator profiles against E-thr and E-util (spec 10.5, hindsight evaluation); the 1,000-run robustness suite; the misspecification experiment (spec 13.2). Compute paired differences with 95 percent bootstrap intervals and Wilcoxon p-values with Holm correction across baselines.

Report every result against docs/preregistration.md, including every miss and every family where SAMANVAY loses. Do not tune, re-run selectively or edit targets. If a result reveals a real bug, record it in docs/milestones/M5-findings.md and ask me before changing anything; fixing a bug after the freeze means a new tag and a stated re-run.
```

### 5.3 (Sonnet): results surface, close M5

```
Session 5.3. Build the Results view in Review from registry.jsonl only: per-family paired differences with intervals against every baseline, USP metrics, robustness results, misspecification results, every row where we lose, a "how this was computed" note and the frozen commit hash on each chart, and CSV download. Charts follow the dataviz rules in docs/phase2.md 3.7 (direct labels, square bars, plain whiskers, no animation). Add a script that regenerates every number used in docs and README from the registry. Run design-reviewer and evidence-auditor, fix must-fix items, then the milestone-report skill for M5 and stop.
```

---

## M6: case study

### 6.1 (Opus): article and figure contracts

```
Session 6.1. Read docs/PLAN.md section 2.6, spec sections 6, 7 and 13.3, and the registry results. Write the article text for the eight sections in a plain technical voice (no marketing language, no filler) in a content file the page will render, using real numbers from the registry via references rather than typed values. For each of the eight figures, specify its contract: which Python functions run in the worker, inputs, outputs, and the interaction. Implement those thin Python entry points in a small module with tests (Bayesian update, auction trace, rollout with common random numbers, classifier on user-moved plans, lease timeline, hash chain tamper). Do not build the figure UI.
```

### 6.2 (Sonnet): figures 1 to 4

```
Session 6.2. Build the page shell at /case-study (68 character text column, IBM Plex Serif body via @fontsource/ibm-plex-serif, Plex Sans headings, Plex Mono numbers, figures break out wider, no hero, no feature grid, no calls to action) and interactive figures 1 to 4 against the contracts from 6.1: Bayesian search update, regret auction stepper, Foresight rollouts with paired intervals, fact-or-value Pareto explorer. Figures run the real Python in the worker. Include loading and failure states and a static fallback image-free description. Design gate, keyboard operation and reduced motion apply.
```

### 6.3 (Sonnet): figures 5 to 8, close M6

```
Session 6.3. Build figures 5 to 8 (lease timeline under silence, flight recorder tamper demo where editing a record visibly breaks the chain and the signature, results summary from the registry, limitations list from spec 13.3). Finish page layout, table of contents as plain text links, print stylesheet, and deep links to sections. Run design-reviewer and evidence-auditor on the page (every claim traced to the registry, a test, or the spec). Fix must-fix items, then the milestone-report skill for M6 and stop.
```

---

## M7: report and release

### 7.1 (Opus): technical report

```
Session 7.1. Read docs/PLAN.md section 6, spec sections 7, 10 and 13, the registry and docs/preregistration.md. Write the 8 to 10 page report in paper/ (LaTeX or Typst; pick one, justify it in an ADR, and make sure it builds in CI and locally): abstract, problem, related work, method, evaluation, results, limitations, future work. Figures and tables generated from the registry by script.

Citations: for every reference, open the original source (publisher or proceedings page, arXiv, DOI) and verify the author list, title, venue and year. Resolve every [VERIFY] flag in the spec reference list or drop the reference. Re-check the literature gap claim in spec 7.3 with a fresh search; if prior work exists, say so in the text and soften the claim. Keep the novelty statement exactly as strong as the evidence. List anything you could not verify in docs/milestones/M7-citations.md.
```

### 7.2 (Sonnet): README, hygiene, accessibility, screenshots

```
Session 7.2. Write README.md (what it is, one-link live demo, a short honest results summary generated from the registry, architecture at a glance, how to run locally and with Docker, how to run tests, repository layout, limitations, licence and data attributions) with no emoji and no marketing language. Finish CONTRIBUTING, CHANGELOG, CITATION.cff. Run a full accessibility pass (contrast in both themes, keyboard-only tour of every surface, labels, focus, reduced motion) and fix issues. Capture screenshots of every surface at 1920 x 1080, 1366 x 768 and phone width into docs/screens/final/ (or list views for me to check by eye if there is no screenshot tool), and the live site's first-load time.
```

### 7.3 (Opus): final audit and release

```
Session 7.3. Read docs/PLAN.md section 10. Run the evidence-auditor over README, docs, report, case study and UI strings, and the design-reviewer over every surface. Work through the definition of done line by line with evidence (commands, test names, URLs, screenshots) and write docs/milestones/M7.md. Fix what fails. Check the production URL in a fresh browser profile (worker boot, mission, replay, tiles, deep link). Prepare the v1.0.0 release notes, tag locally, and stop. Do not push, deploy or publish: ask me.
```

---

## Optional (ask first)

### 8.1 (Opus): decentralised planner

```
Session 8.1. Read docs/PLAN.md section 7 and spec section 7.1 (Choi, Brunet and How 2009). Add consensus-based bundle allocation as a selectable planner alongside the central auction, behind the same interfaces, with the firewall and shield unchanged. Evaluate it against the central auction under comms loss and degraded links using the frozen protocol as a clearly labelled post-freeze study (new tag, new preregistered targets before running). Report honestly where it wins and loses.
```

### 8.2 (Opus): ROS 2 adapter

```
Session 8.2. Read docs/PLAN.md section 7 and spec section 19.4. First tell me the real setup cost on Windows 11 (WSL2, ROS 2, PX4 SITL) and wait for my go-ahead. Then implement a ROS 2 adapter for the three-method AgentAdapter, run three simulated airframes under PX4 software-in-the-loop, and show the planner running unchanged through it. Keep it in a separate package; do not touch the core.
```
