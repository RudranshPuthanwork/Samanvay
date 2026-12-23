# SAMANVAY audit v3 (session 0.1, 6 November 2026)

Audit of commit `7ebed79` plus the session 0.1 housekeeping. One row per spec item (W0 to W6, C1 to C7), per demo beat, and per Phase 2 and Phase 3 item. The one-page summary is section 11, at the end.

**Headline.** The repository builds, and all 24 tests pass, but the system does not do what `docs/status.md` and `docs/functional-audit.md` say it does. Left alone for 30 simulated minutes it finds no survivors and delivers nothing. The numbers on screen that look like reasoning (Foresight, explanations, the evidence table) come from constants in the code.

Status words: **works**, **partial**, **stub** (looks finished, no real logic behind it), **missing**, **broken** (exists, and does the wrong thing or crashes).

The Session column proposes where each fix goes. `0.2` is backend, `0.3` is front end, and `Mx` is the later milestone that already owns the item.

## 1. How this was run

| What | How | Limits |
|---|---|---|
| Static read | Every file under `samanvay/`, `src/`, `tests/`, `scripts/`, plus the spec, `DESIGN.md`, `docs/` | `public/` data files sampled, not read in full |
| Mission probes | Python scripts that drive `MissionOrchestrator` with no teleports. Output in `logs/audit-probe{1,2,3}.log`, scripts in `logs/audit-probes/` | `logs/` is git-ignored, so the lines that matter are quoted here |
| Live server | `serve` in the background on 127.0.0.1:8000, driven by a WebSocket client that sends the messages the UI sends (`logs/audit-ws.log`) | |
| Ten beats | Real console in headless Chrome over CDP: real buttons, real server, screenshots in `docs/screens/audit-v3/` (`logs/audit-walk.log`) | Scripted clicks, not a human. Software WebGL (SwiftShader), so **fps figures are not a laptop reading** |
| Map clicks | Not clicked in the browser: targeted injection, no-fly vertices, zone hover, building and survivor picks | Judged from the code plus the exact payload sent over the WebSocket |
| Offline | All 136 browser requests went to 127.0.0.1:8000 | Wi-Fi was not switched off |
| Not run | `docker build` (Docker is not installed), coverage (`pytest-cov` is not installed), the milestone-report skill (session 0.3) | |

The evaluation ran from a temporary directory, so the tracked `registry.jsonl` is unchanged.

## 2. Commands

| Command | Status | Evidence | Fix | Session |
|---|---|---|---|---|
| `pytest -q` | works | `24 passed, 1 warning in 3.00s` | Passing does not mean the features work: the tests teleport agents and force state (section 9) | 0.2 |
| `npm run check:design` | works | `PASSED`, after the new rules in this session | Blind spots: Mono on prose, `active:scale`, three-card grids, all-caps literals | 0.3 |
| `npm run typecheck` | works | exit 0 | 59 uses of `any` | M1 |
| `npm run build` | works | exit 0, `built in 10.95s`; main chunk 2,246 kB | Split the chunk | M4 |
| `npm run lint` | missing | `npm error` no such script; no ESLint or Prettier config, though `CLAUDE.md` lists the command | Add config and script | M1 |
| `ruff check .` | broken | exit 1, `Found 159 errors`, including `F821 undefined-name` | Fix F821 now, the rest in M1. No ruff config exists | 0.2, M1 |
| `ruff format --check .` | broken | `43 files would be reformatted` | Format | M1 |
| `mypy samanvay` | broken | `Found 20 errors in 4 files`; it names both real crashes (`find_astar_path`, `base_station`) | Fix those two now, the rest in M1 | 0.2, M1 |
| `lint-imports` | broken | exit 1: `samanvay.server is not allowed to import samanvay.core.truth` (through the orchestrator) | Fix with W-CORE-1 | 0.2 |
| `serve` | works | `/health` returns `{"status":"ok",...}` | `python -m samanvay serve` from spec 5.2 fails: `No module named samanvay.__main__` | 0.2 |
| `run` | partial | `Survivors aided: 0 \| Decisions logged: 12` after 600 s; exit 0 | No log file written, so nothing to replay or verify. `--agents` and `--log-path` from `SUMMARY.md` do not exist | 0.2 |
| `replay` | missing | `invalid choice: 'replay'` | Build it with W6-5 | 0.2 |
| `evaluate` | stub | Every comparison on F1 and F4 prints `Mean Delta ESA = +2.50 [95% CI: +2.50, +2.50]` with 0 survivors aided by every policy | See W-EVAL-1 | 0.2, M5 |
| `doctor --offline` | stub | Prints fixed `PASS` strings. `cli.py:143-150` checks nothing, and says import-linter passes when it fails | Run the real checks and a mission with sockets refused (spec 5.2) | 0.2 |
| `scenario` | partial | Prints a manifest; F1 to F4 are the same world (W0-8) | See W0-8 | M5 |
| `verify-log` | partial | `PASS` on a saved `/api/report`, `FAIL - Tampered record 4` after one edit. No signature check; a missing file gives a traceback | Verify the signature, handle errors | 0.2 |
| `keygen` | broken | `AttributeError: ... has no attribute 'Hex'`. It would discard the private key even if it ran | Fix, and write the key to a file | 0.2 |

## 3. W0 to W6

| ID | Item | Status | Evidence | Fix | Session |
|---|---|---|---|---|---|
| W-CORE-1 | Truth/belief firewall (5.4) | partial | `test_truth_belief_firewall` passes, `lint-imports` fails. `orchestrator.py:293` looks up `truth.survivors` to decide a verification, `simulator.py:246` copies true urgency into belief at first detection, and `/api/report` returns true survivor cells | Verification from sensor results only. Route truth through the simulator. Keep truth out of `/api/report` until mission end | 0.2 |
| W-CORE-2 | Frozen schemas (5.3) | partial | `DecisionKind` adds `TASK_CLOSED`, `DISPATCH`, `SHIELD_REFUSAL`, `POLICY_CHOICE` with no version bump. `RELAY_MOVE`, `SHED`, `LEASE_EXPIRE` are never emitted. Spec `MISSION_CONFIRM` is `CONFIRM_MISSION` in code | Bump the schema or remove the extras, drop `SHIELD_REFUSAL`, match message names, validate every inbound message | 0.2 |
| W-CORE-3 | Plugin interface (5.5) | stub | Protocols exist, no `inspection_crawler`, and `STANDARD_AGENT_TYPES` is a closed dict | Planned | M3 |
| W-EVAL-1 | Evaluation and baselines (10) | stub | The window is 60 s. S's `expected_aid` is the Foresight constant, while baselines score `survivors_aided * 0.95, 1.1, 1.3` (different invented multipliers). So +2.50 is `2.50 - 0`, not a measurement. `registry.jsonl`: all policies aid 0 | Stop presenting this now. Real metrics from true outcomes, one formula for all policies | 0.2 (remove), M5 (build) |
| W-EVAL-2 | B3, USP study, robustness suite, misspecification, freeze | missing | No `samanvay/eval`; `ortools` installed, unused | Planned | M5 |
| W0-1 | Reproducible scenarios | works | Same seed gives the same manifest; `test_replay_determinism` | | |
| W0-2 | Map (6.1.1) | partial | The sim always uses a synthetic 8-cell street grid (`map.source = synthetic`). OSM buildings are only drawn over it (`02-operate-launch.png` against `07-2d-plate.png`) | Rasterise each zone's OSM data into the sim grid | M2 (2.1) |
| W0-3 | Agent roster (6.1.2) | partial | Speeds, ranges and payloads match. Capability names differ from the spec. Bands are scouts 2 and 1, cargo 2, relay 3; spec says relay 4, scouts 2 to 3, cargo 1 | Use spec bands (fixes W5-2) | 0.2 |
| W0-4 | Quake, damage, survivors (6.1.3) | partial | Structure is right. Epicentre fixed at (12, 38), survivor count is `Poisson(8)` not `Poisson(mu * collapsed)`, noise 0.05 not 0.1 | Align with the spec or record the change | 0.2 |
| W0-5 | Initial belief prior (6.1.3 item 5) | missing | `prior sum t0 0.0`. `search_prior` is never set, and a Bayes update of 0 stays 0 | Build the prior from footprints and expected intensity. **This one line blocks all search** | 0.2 |
| W0-6 | Plume and wind (6.1.4) | broken | Peak hazard `0.378` in 1,800 s, `peak no-fly cells 0`. At dt=1 the plume does not move: centroid `(32.0, 22.0)` after 120 s of 6.5 m/s wind, against `(48.01, 22.0)` at dt=5, because the shift is rounded to whole cells. No wind random walk, no headwind effect on drones | Semi-Lagrangian advection, update every 10 s, tune emission so hazard reaches 0.5 | 0.2 |
| W0-7 | Scheduled events (6.1.5) | broken | Each fires twice (`('AFTERSHOCK','scheduled'): 2`) because `events_this_tick` is not cleared after return. After any 0.5 s injection step none fire (`t now 500.5 scheduled seen: []`). Stochastic events are absent | Clear the list, fire on a crossing test (`prev_t < t_s <= t`), add stochastic events | 0.2 |
| W0-8 | Families F1 to F4 (6.1.6) | stub | `F2/F3/F4 same survivors True same terrain True`. `family` only changes the id, while the UI offers F4 "Night & degraded comms" | Show F1 only until built | 0.3 (label), M5 |
| W1-1 | Grammar parser (6.2) | partial | The demo sentence gives ASR 1, 2, 3 (`test_mission_parser_and_auction`). Substring matching ("all" hits "small"). `unparsed_spans` is computed and dropped. No out-of-scope refusal | Word boundaries, return spans, refuse out of scope | 0.2 |
| W1-2 | Operator confirmation (6.2.2) | missing | `MISSION_SUBMIT` starts the run at once, confirmed in `logs/audit-ws.log`: `ticks after submit with no CONFIRM: 3`. Nothing returns the parsed spec | Split submit (return spec, stay paused) and confirm | 0.2, 0.3 |
| W1-3 | LLM path, held-out parse test | missing | LLM cut by `DESIGN.md` section 8 and `CLAUDE.md`; parse test not built | Record the cut in an ADR; build the parse test for the grammar | M1, M5 |
| W2-1 | Task generation (6.3.1) | stub | One SEARCH per quadrant at its centre cell: fly there, stop. No sub-sectors, no boustrophedon, SEARCH never completes (`task status Counter({'assigned': 6})` after 1,800 s), `depends_on` unused, no RTB | Build sub-sectors, sweeps, completion, queue advance | 0.2 |
| W2-2 | ESA currency (6.3.2) | partial | `compute_survivor_value` matches the formula; `compute_plan_esa` is never called | Use it for real plan ESA | 0.2 |
| W2-3 | Regret auction (6.3.3) | partial | Regret ordering is real, and `test_hypothesis_auction_feasibility` passes. Bids are `val / (1 + dur * 0.01)` (the hand weighting IA-01 removed), append only (IA-02), straight-line distance, flat battery gate | Cheapest insertion, loss in ESA, reserve gate | 0.2 |
| W2-4 | Bayesian search (6.3.4) | broken | Update formula correct. `detections 0`, `discovered 0 / 7` in 30 minutes. VERIFY sets posterior to fixed 0.93 or 0.05. Threshold 0.35 in code, 0.25 in spec | W0-5, then real verification scans and spec thresholds | 0.2 |
| W2-5 | A* and routing (6.3.5) | partial | Search is correct, with a hard block only. No hazard edge cost. `a_star_grid` uses ground terrain for every agent, so a drone sent to a building cell gets no route and no message | Per-class routing everywhere, add hazard cost | 0.2 |
| W2-6 | VERIFY to DELIVER chain | broken | DELIVER `requires=["cargo_bay"]`, which no agent has: `deliver ('pending', None, ['cargo_bay'])`. The log still says `Assigned cargo-1 ... 0.85`. `d_assign.get(deliv_tid, "cargo-1")` always returns the default | Use a real capability, log the real winner | 0.2 |
| W3-1 | Radio graph (6.4.1) | works | Connectivity tracks position and denial; radio edges reach the map | | |
| W3-2 | Computed reserve (6.4.2) | partial | Straight line plus flat 5 %, not `(1 + 2 cv)`, floor 0.12. `reserve_required` stays at `0.15` for every agent all run, so the roster tick is static. Code duplicated in `core/reserve.py` and `w3/leases.py` | Spec formula, write it to state, delete the copy | 0.2 |
| W3-3 | Energy, return to charge | broken | Idle agents drain at flying rate, nothing recharges, I2 skips idle agents. By 1,800 s: `scout-1, scout-2, cargo-1 lost, battery 0.0`, two of them still beside the base | Hover and ground drain rates, recharge, return at reserve | 0.2 |
| W3-4 | Leases (6.4.3) | broken | Flat 120 s, renewed forever: `distinct lease expiries [121, 241, 361, 481, 601]`, `LEASE_EXPIRE records 0`. No ETA-based expiry, release, reconcile, or onboard fallback | Build the lifecycle | 0.2 |
| W3-5 | Relay placement (6.4.4) | partial | Relay moves to a midpoint. No candidate scoring, no `RELAY_MOVE` record | Build the scoring search | 0.2 |
| W3-6 | Message queue (6.4.5) | stub | `enqueue` is never called, so the queue is always empty. `process_tick` runs twice a tick. Budget 4, spec 3 | Feed real messages, type table first | 0.2 |
| W4-1 | Rollouts (6.5.1, 6.5.2) | stub | `foresight.py` draws `base_aid * noise` and uses `belief` only for `t`: `empty belief vs full-plume belief 2.5 2.5`. `base_aid` is typed in `orchestrator.py` (2.50, 2.90, 3.40). A Python loop, not vectorised | Write the rollout engine over belief. **Largest item in the audit** | 0.2 |
| W4-2 | Common random numbers | broken | One generator is consumed in sequence, so plans get different draws. Identical plans give `d_esa ci (-0.01, 0.08)`, means `2.48, 2.51` (should be exactly 0) | Pre-generate shared draws | 0.2 |
| W4-3 | Candidate generation (6.5.3) | missing | Two hard-coded plan names, no real plans behind them | Current, repair, re-solve, veto, shed | 0.2 |
| W4-4 | Fact/value classifier (6.5.4) | partial | The two-plan rule exists and `test_foresight_rollout_classifier` passes. No P1 outcome, Pareto front, POLICY branch or MISSION_AT_RISK. A FACT result never switches a plan. Bootstrap 200, spec 1,000. Epoch every 20 s, spec 30 s and on events | Implement 6.5.4 in full | 0.2 |
| W4-5 | TTI | stub | From the index of the first loss rollout, and absolute time shown as seconds: `180s`, `80s`, `400.5s` in one run. `Wind ... TTI drops to ~5 min` is a typed string | Compute it per spec, show time remaining | 0.2 |
| W4-6 | VoI, shedding, N halving | missing | No code. UI title reads `Comms queue (VoI priority)` | Build after W4-1 | 0.2 or M5 |
| W5-1 | Invariant checks (6.6.1) | partial | I1 to I6 exist, on current position only: no 60 s look-ahead, no forecast. I4 radius 2, spec 1 | Check the committed route | 0.2 |
| W5-2 | Overrides | broken | Scout-1 and cargo-1 share band 2 at the base, and the shield holds **scout-2**, which is not in the conflict, wiping its route: `scout-2 (2,1) holding` for the whole run, 7 identical records at launch. One of two scouts is lost to a false positive | Hold a member of the conflicting pair, log once per episode | 0.2 |
| W5-3 | Operator commands | broken | Checks the destination only: `(2,2)->(40,2) across column 20: (True, 'COMMAND_APPROVED')` through a forced no-fly band. `in 40 s` is a typed string | Check the planned route; report the real hazard and lead time | 0.2 |
| W5-4 | Escalation manager (6.6.2) | partial | Options and default exist. No queue, rate limit or batching: `Escalations/hr 93.5`, target 6. Default is candidate 0, not the policy rule. `handle_timeout` is never called: the browser's timer submits the default, logged as `Operator selected` | Server-side timeout logged `DEFAULT_ON_TIMEOUT`, rate limit, spec default rule, record `operator_choice` and response time | 0.2 |
| W5-5 | Shield isolation | works | `test_workstream_isolation` passes; no W2 or W4 imports | | |
| W6-1 | Contrastive explanations (6.7.1) | broken | Template defaults are invented facts: risk `3 % to 2 %`, rescue failure `22 % to 8 %`, `S1 9 minutes sooner`, `2 % risk`, `19 %`. Callers pass typed deltas (0.45, 0.85, 0.35, 0.90, 0.20). The log says 19 % while the dialog beside it says 22 % (`05-escalation.png`) | Fill only from the record and Forecast; remove every default | 0.2 |
| W6-2 | Fidelity test (6.7.2) | stub | `test_1000_explanation_fidelity` passes values into a template and finds them again, with a 0.05 tolerance, and only a subset. It never looks at a record from a run | Parse every number in records from real runs | 0.2 |
| W6-3 | Hash chain | works | `test_decision_logger_hash_chain`; live log `PASS`, one-field edit `FAIL` | Log is memory only, lost on restart | 0.2 |
| W6-4 | Ed25519 signing | stub | `sign_log_digest` is called only by `tests/test_crypto.py`. No run is ever signed; `/api/report` carries no signature | Sign at mission end, verify in `verify-log` | 0.2 |
| W6-5 | Replay (6.7.3) | partial | Same seed and inputs give the same digest, including with injected events (`identical: True`). No event log is written and no command replays one | Record inputs, add `replay` | 0.2 |
| W6-6 | After-action report (6.7.4) | partial | `/api/report` works, nothing calls it (`AfterActionReportView.tsx` is unreachable). No event timeline by origin, operator response times, or trust boundaries in the UI | Move the content into Review | 0.3 |

## 4. C1 to C7

| ID | Item | Status | Evidence | Fix | Session |
|---|---|---|---|---|---|
| C1 | Mission map | partial | Renders at 1920 and 1366 with no overflow (`[1366,768]`). No planned routes in 3D, no re-plan ghosts, plume forecast or event marker. Agents unreadable (P2-A5) | See P2-B and P3-5 rows | 0.3, M2 |
| C2 | Agent roster | partial | Table and link state work. No lease countdown or queue. `2000% · res 15%` after a battery fault (`04-battery-fault.png`). Shows `5 active` when failed or lost | Lease and queue columns; count real states | 0.2, 0.3 |
| C3 | Foresight chart | partial | Shows live `FORECAST`, but the data is W4-1. Bars, not a distribution. Axis fixed at 4.0. No hover for the paired difference. Recharts is installed and unused | Plot real distributions | 0.3, M2 |
| C4 | Decision log | partial | Live, hash shown, row click works. Raw enums, no "why not" expansion, no event rows | See P2-A3 | 0.2, 0.3 |
| C5 | Escalation dialog | partial | Opens with options, countdown, keyboard. **No Pareto plot** (`svg in modal: 0`), the climax of the demo. Centred over the map, not over the right zone | Build the plot from real data | 0.3 |
| C6 | Comms queue | stub | Always `Queue empty`, `Budget: 4/4` (W3-6) | Follows W3-6 | 0.2, 0.3 |
| C7 | After-action report | partial | Review stage has decisions, shield table, evidence. `STATUS: PASS (Ed25519 digest verified)` is a typed string: nothing was signed or verified (`ReviewStage.tsx:172`) | Show real `verify-log` output; see W6-4 and W6-6 | 0.2, 0.3 |

## 5. Ten beats of spec section 17

`docs/functional-audit.md` marks all ten as works. Its evidence is `test_walk_ten_beats`, which moves agents by assignment and forces plume values.

| Beat | Status | Observed in the running app | Blocking items |
|---|---|---|---|
| 1 Hook | partial | Clock reads `awaiting mission`, five agents exist. Brief has no map at all (`canvas count on Brief: 0`). Stated scenario `F1_s0042` is not on any map | P2-C1 |
| 2 Mission | partial | Launch works; phases are static text. With `Search sector D only` typed, the screen still shows ASR 1, 2, 3 and "Sectors B & C". No confirm step | W1-2 |
| 3 Launch | broken | Log fills with `SHIELD OVERRIDE: scout-2 forced HOLD`. No bids shown, no sweep, no cooling heat map (nothing to cool) | W5-2, W2-1, W0-5 |
| 4 Uncertainty | broken | No natural detection. Injected: VERIFY spawned, closes if a scout arrives. A true one spawns a DELIVER nobody can win, and survivors aided stays 0 | W0-5, W2-4, W2-6 |
| 5 Comms loss | partial | Link goes red, lease set, but no countdown in the UI, no relay response, no reconnect handling. Logged as `SWITCH_PLAN` though no plan changed | W3-4, P2-A2 |
| 6 Aftershock | broken | Button cells hit no route, so nothing happens. Map injection is a no-op. If a drone route is hit, list cells do not match; tuple cells (scheduled events) crash with `NameError: find_astar_path` | Crash-1, P3-5.3 |
| 7 Value question | stub | Dialog opens on any wind change from constants: `P-smoke-edge` is `base_aid 3.40, risk_factor 6.3` in the orchestrator. Smoke did not move. No plot. Choosing logs `SWITCH_PLAN`, nothing changes | W4-1, W0-6, C5 |
| 8 Safety | broken | No control sends `OPERATOR_COMMAND`. Over the WebSocket, a command into the plume source was **approved**: `#19 DISPATCH ... route_to_32_22`. Hazard never reaches 0.5 | W0-6, W5-3, P3-5.7 |
| 9 Judge mode | stub | The button only flips a local flag. Seed and family only change the header: it read `F4_s0101` while the server ran `F1_s0042` | P3-J |
| 10 Evidence | stub | Five `WIN` rows of `+2.50` with CI `[2.50, 2.50]`, zero survivors aided. Baselines mislabelled (`B1 Fixed relay`, `B2 No leases`; the spec defines neither) | W-EVAL-1 |

## 6. Phase 2

| ID | Item | Status | Evidence | Fix | Session |
|---|---|---|---|---|---|
| P2-A1 | KPI follows Foresight | partial | Equal to the latest forecast (`2.5` and `2.5`), so that symptom is fixed, but the forecast is a constant with noise. `2.50` fallback in `orchestrator.py:520`, `0.00` in the UI before a mission | Real Foresight; no fallback number | 0.2 |
| P2-A2 | Decision kinds match real changes | broken | `COMMS_LOSS` logs `SWITCH_PLAN` (no change). `AGENT_FAILURE` logs `REASSIGN` with `REAUCTION_PENDING` (no re-auction runs). Escalation answers log `SWITCH_PLAN` (no change). `WEATHER_CHANGE` always logs `ESCALATE` | Emit a record only on a real change; plain events become event rows. Run the re-auction | 0.2 |
| P2-A3 | Contrastive log text, events separate | broken | `events_this_tick` is sent and **never read by the UI**, so no event or origin is ever visible. Raw text: `SHIELD_OVERRIDE`, `SHIELD OVERRIDE: scout-2 forced HOLD`, `chose LEASE_EXECUTION over IMMEDIATE_RTB`. A battery fault reads `Refused: Battery fault...` | Spec templates, event rows with origin, display names for enums | 0.2, 0.3 |
| P2-A4 | Foresight note | partial | Now wraps, no truncation. Still reads `Statistically indistinguishable from candidate plans: current plan P-current remains preferred.` | Rewrite from spec wording | 0.2 |
| P2-A5 | All five agents visible | broken | 3D: agents are a few pixels near the zone corner (`02-operate-launch.png`). Drawn as unlabelled circles, against `DESIGN.md` 6.2. `st.type === "cargo"` never matches `cargo_drone`, so cargo and relay get altitude 0. `d.battery <= 20` is always true on a 0 to 1 scale, so every outline is red. 2D plate shows all five but `SC` twice, no `BS` | Fixed-pixel symbols with labels, fix type and battery checks, labels `S1 S2 C1 R1 X1` | 0.3 |
| P2-A6 | Paused before mission | partial | Server starts paused (`ticks before mission: 0`). `SIM_CONTROL play` runs it with no mission (`ticks 3 t 3.0`), and injection steps it. Reload loses the client's mission flag | Server refuses play and inject before confirm, and sends mission state in `SNAPSHOT` | 0.2, 0.3 |
| P2-A7 | Real test of the mission chain | broken | The test passes by teleporting agents (`test_integration_beats.py:60,73,92`) and forcing plume (`:120`). Without that, the chain breaks at the first step | Rewrite without state edits once the chain works | 0.2 |
| P2-A8 | Test coverage | partial | 24 tests, Hypothesis for I1 to I4, auction, reserve. 90 shield examples, no routes or generated maps. No I5, I6 property test | Extend alongside fixes | 0.2, M1 |
| P2-A9 | Real `evaluate` | stub | See W-EVAL-1. 60 s window, 5 seeds | See W-EVAL-1 | 0.2, M5 |
| P2-A10a | Firewall not called cryptographic | works | `git grep` finds no such wording; `status.md` says "AST walk and import-graph check" | | |
| P2-A10b | No MIL-STD or NASA claim | works | `git grep -i` finds none outside `docs/phase2.md`, `PLAN.md`, `SESSIONS.md` | | |
| P2-A10c | Devanagari समन्वय | partial | Spelling correct: U+0938 092E 0928 094D 0935 092F. The font is never imported (`devanagari faces: 0`), so it falls back to a system face | Import `@fontsource/ibm-plex-sans-devanagari` | 0.3 |
| P2-A10d | Other false claims removed | broken | See section 8 | See section 8 | 0.2 |
| P2-B1 | Real city in 3D | partial | OSM buildings extruded, roads and water drawn. `MapRenderer` interface does not exist. Collapse never lowers a building, and its colour check indexes sim terrain with OSM coordinates. No auto orbit | Tie to the sim | M2 |
| P2-B2.1 | Ghost futures | stub | `MumbaiMap.tsx:727` draws the current route with a loop-index jitter. Forecasts contain no paths. Phase 2 says such a visual must be deleted | Delete now; rebuild on real rollout paths | 0.3, M2 |
| P2-B2.2 | Belief contours | broken | d3-contour is wired, input is all zeros, so nothing draws | Follows W0-5 | 0.2 |
| P2-B2.3 | Wind flow field | partial | Heading follows wind. Particle positions are a fixed pattern, speed unrelated to wind | Advect by the vector | M2 |
| P2-B2.4 | Altitude tethers | partial | Scouts only (P2-A5); altitude is by type, not band | Use `alt_band` | 0.3 |
| P2-B2.5 | Trails, re-plan ghosts | partial | Trails drop off at 20 s wall time with no alpha fade. `ghost_route` never drawn on the 3D map | Fade by age, draw ghosts | M2 |
| P2-B2.6 | Radio topology | partial | Arcs drawn, fixed width, no broken-link style, no lease ring. Agents at x or y 0 are dropped by `!p1[0]` | Width by margin | M2 |
| P2-B2.7 | Damage and plume | partial | Plume is dots on the current field. No polygon, no forecast boundary, no damage by height | Build | M2 |
| P2-B2.8 | Event shockwave | missing | No code | Build | M2 |
| P2-B2.9 | Replay scrubber | partial | Tick marks real. Dragging filters table rows only; the map does not replay | Replay from the log | M2 |
| P2-B3.1 | Sentence case, no uppercase | partial | Section labels fixed; gate now covers it. All-caps literals remain: `PAUSED`, `STATUS: PASS`, `GENESIS`, `LOSS`, `WIN`, `AFTERSHOCK` buttons | Rewrite the literals | 0.3 |
| P2-B3.2 | Mono for numbers only | broken | 73 `font-mono` uses, many on prose and buttons. 99 sizes under 12 px, 14 `font-bold` with no 700 weight loaded | Sweep; add a gate rule for sizes | 0.3 |
| P2-B3.3 | © and truncation | partial | © fixed. `truncate` remains in five places, including the mission line | Wrap | 0.3 |
| P2-B3.4 | No blue glow | works | None in CSS or screenshots; gate pattern already present | | |
| P2-B3.5 | Spacing, map 68 % | partial | `w-[68%]` confirmed. Four boxed panels float over the map | Quieter map chrome | 0.3 |
| P2-C1 | Brief stage | partial | Seed and family buttons change only a label. No map preview. Parsed phases static. Roster typed by hand and wrong: `12 m/s`, `120m` against spec 8 m/s, 300 m. Invented text about "SV Road corridors". Sliders have no effect, and `risk_tolerance=0.2` is logged whatever was chosen | Read it all from the server | 0.2, 0.3 |
| P2-C2 | Operate stage | partial | See C1 to C6 | | 0.3 |
| P2-C3 | Review stage | partial | Uses tabs, against "no navigation beyond the stage switch". Three-card grid at `ReviewStage.tsx`. Hard-coded offline fallback evidence is presented as results when the server is down (`ReviewStage.tsx:54`) | Delete the fallback; replace tabs and cards | 0.3 |
| P2-D | Dependencies, pinning | partial | Installed, no external requests. Caret ranges are not pinned. `react-map-gl`, `recharts`, `d3-scale`, `d3-array` never imported. `pyproj` is missing from `requirements.in` | Pin, prune | M1 |

## 7. Phase 3

| ID | Item | Status | Evidence | Fix | Session |
|---|---|---|---|---|---|
| P3-0a | `POLICY_SET` is a real logged message | partial | Real message and record, `test_websocket_policy_set`. The orchestrator never reads policy (`orchestrator reads policy: False`), so presets change nothing | Apply policy | 0.2 |
| P3-0b | Kinds match the schema | partial | Live records use `SHIELD_OVERRIDE`; `SHIELD_REFUSAL` remains in both schemas. See W-CORE-2 | | 0.2 |
| P3-1.1 | Strategic view | partial | All of Mumbai renders from local tiles, labelled `simulated` (`06-strategic.png`). Intensity rings not visible in the capture; check on real GPU | Check rings | M2 |
| P3-1.2 | Operating zone | broken | Choosing a zone or cell size changes the drawing only. The server never hears of it, so the sim stays on its synthetic grid. Picking Colaba or 20 m moves agents over different streets with the same world | Pass zone and cell size to the server | M2 (2.1) |
| P3-1.3 | Zone library | partial | Five zones cached (`test_api_zones_library`). `/api/zones/generate` returns a fixed `progress: 100` and generates nothing, and no UI calls it. The test accepts either outcome | Real flow, or remove | M2 |
| P3-2 | Dependencies | partial | See P2-D | | M1 |
| P3-3.1 | `mumbai.pmtiles` | works | 15 MB, loads locally | | |
| P3-3.2 | Range requests | partial | `test_mumbai_pmtiles_range_request` passes; 206 seen live. Suffix ranges wrong: `bytes=-100` returns `bytes 0-100/15619869` | Handle suffix ranges | 0.2 |
| P3-3.3 | Own style, no text or icon layers | works | `mapStyle.ts` has background, fill, line, fill-extrusion only | | |
| P3-3.4 | Dim outside, zone frame | partial | Dim and 1 px frame present. No corner ticks; scale bar is text | Add | M2 |
| P3-3.5 | Attribution | partial | Correct text on 3D at 12 px; 10 px on the 2D plate | 12 px | 0.3 |
| P3-4 | One coordinate system | partial | `tests/test_coordinates.py` passes. Python and TS agree to 7 decimals at three cells. It is two implementations, not one module, and it maps to a world the sim does not use | Generate one from the other or add a shared fixture test | M2 |
| P3-5.1 | Zone picker | partial | Works in strategic view by code. None in Brief. Only cached rectangles, no free picking | Add to Brief | M2 |
| P3-5.2 | Epicentre placement | partial | Click only, no drag. Ranking is computed in the browser (`earthquake.ts`), and never reaches the scenario generator | Move to the server | M2 |
| P3-5.3 | Targeted injection | broken | Map sends `{cell}`. Aftershock reads `cells`, so `terrain (16,8): road`, no effect. Battery, failure and comms read `agent_id`. A map-targeted comms loss hits rover-1 in truth and scout-2 in belief (`truth denied: ['rover-1']`, logged as scout-2). Agents cannot be targeted. Battery fault sets `20.0` on a 0 to 1 scale | One event schema, real targeting | 0.2, 0.3 |
| P3-5.4 | Agent focus | partial | Selection and Follow work. No route highlight. Readout wrong: `1%` battery, `0%` reserve, lease as absolute time | Fix units | 0.3 |
| P3-5.5 | Inspect | stub | Building readout is typed: `moderate (grade 2)`, `0.12`, `0.04` for every building (`MumbaiMap.tsx:624`). No task on survivors | Serve real values, or remove | 0.2, 0.3 |
| P3-5.6 | No-fly polygon | broken | `AttributeError: 'ScenarioManifest' object has no attribute 'base_station'`, swallowed in the receive loop: no effect, no log, no message to the operator | Fix; route through the shield | 0.2 |
| P3-5.7 | Operator override | broken | Always refused: `agent.battery > 15.0` on a 0 to 1 scale (`#20 ... OVERRIDE_REJECTED`). The approved branch would then raise on a frozen model. The UI sends the task id `"undefined"`. No right-click menu | Fix check and state update; add a UI | 0.2, 0.3 |
| P3-5.8 | Escalation preview | stub | With no routes on candidates, it falls back to all current routes, the same for every option. Target fixed at `[38, 14]` (`App.tsx:433`). Camera return branch can never run, as the target is null once the dialog closes | Plan routes in the forecast | 0.2, 0.3 |
| P3-5.9 | Log row to map | partial | Regex on explanation text; silent if it holds no id or cell | Use structured fields | 0.2, 0.3 |
| P3-5.10 | Scrubber in Operate | partial | Works on a client tick buffer, not the signed log, and only since page load | Replay from the log | M2 |
| P3-5.11 | Camera and keys | partial | Space, F, Esc, arrows work. Speed keys 1, 2, 5 only. Speed is squared: `speed 5: ... 23.2x` (dt and sleep both scale) | Fix speed; keys 1 to 5 | 0.2, 0.3 |
| P3-5.12 | Layer controls | works | Toggles and two opacity sliders work | | |
| P3-J | Judge mode | stub | Flag only; `judge_injected` never used in the app | Wire or remove; server applies seed and family | 0.2, 0.3 |
| P3-6 | Visual direction | partial | Palette and flat shading hold. Establishing move only on zone change. Camera return broken | See rows above | M2 |
| P3-7.1 | Frame rate | partial | Readout and throttle exist. Software GL showed 58 fps, 37 during escalation. **No laptop reading exists** | Owner reads it on hardware | M2 |
| P3-7.2 | No external requests | partial | 136 of 136 to 127.0.0.1. Wi-Fi not switched off. WS and evidence URLs are hard-coded to `127.0.0.1:8000`, so any other host or port fails | Derive from `location` | 0.3 |
| P3-7.3 | WebGL loss falls back to 2D | missing | Handler only logs a warning (`MumbaiMap.tsx:280`) | Switch to the 2D plate | 0.3 |
| P3-7.4 | Background servers, timeouts | works | Followed this session | | |
| P3-8 | Acceptance list | partial | Pass: coordinate tests, `check:design`. Fail or partial: all others | Re-run at M2 close | M2 |

### Other defects found

| ID | Defect | Status | Evidence | Fix | Session |
|---|---|---|---|---|---|
| Crash-1 | `find_astar_path` undefined | broken | `NameError` when tuple cells hit any route. Scheduled aftershocks use tuples. The exception escapes the WebSocket loop | Use `find_path`, compare cells as tuples | 0.2 |
| Sec-1 | Path traversal on zones | broken | `/api/zones/..%5C..%5Cpackage` returns `package.json` (Windows backslash) | Allowlist zone ids | 0.2 |
| Run-1 | Each socket runs its own loop | broken | `sim rate with 2 sockets 1.99x`: a second tab doubles speed | One loop, broadcast | 0.2 |
| Run-2 | Local bind | broken | `Dockerfile` and `docs/deployment.md` use `--host 0.0.0.0`, against spec 5.2 and PLAN section 4 | Bind 127.0.0.1 or document the exception | 0.2 |
| A11Y-1 | Contrast, motion, labels | broken | `ink-3` is 4.03 on dark surface, 3.94 on light, 3.49 on light ground (needs 4.5). `prefers-reduced-motion` 0 uses, 1 `aria-` attribute, no error boundary | Darken tokens, add support | 0.3 |
| Dead-1 | Dead code and leftovers | partial | `DeckMapRenderer.tsx` (619 lines), `AfterActionReportView.tsx` (180), `src/data/osm_vile_parle.json`, `public/assets/` (15 MB duplicate), `scripts/find_build.py`, `find_sections.py`, `spec_headings.txt`, `SUMMARY.md` | Delete; PLAN section 1 item 3 asks for this | 0.3 |

## 8. Claims in docs that are not true

| Claim | Where | Truth | Fix |
|---|---|---|---|
| Every row "Built & Tested" | `docs/status.md` (old) | Rewritten this session | Done |
| All ten beats "works" | `docs/functional-audit.md` | See section 5 | Marked superseded this session |
| "digitally signed at mission completion using Ed25519" | `README.md:14`, `SUMMARY.md`, `status.md` (old) | No run is signed | Implement, or delete the claim |
| "Foresight Monte Carlo ... Common Random Numbers", "vectorized" | `README.md:12`, `SUMMARY.md` | Constants plus noise, not CRN, a Python loop | Rewrite after W4 |
| "Offline verification ... PASS", "ALL PASS" | `doctor` output, `SUMMARY.md` | Printed strings | Real checks |
| "import-linter verified", "Enforced by import-linter" | `doctor`, `CLAUDE.md` | `lint-imports` exits 1 | Fix contract |
| "PASSED (6/6 tests)" | `SUMMARY.md:75` | 24 tests | Delete `SUMMARY.md` |
| `run --agents`, `--log-path`, `evaluate --output`, `verify-log --log-path` | `SUMMARY.md`, `CLAUDE.md` (fixed here) | Flags do not exist | Delete `SUMMARY.md` |
| "S vs B1 (Fixed Relay)", "B2 (No Leases)", held-out evaluation | UI, `functional-audit.md` | Not the spec's baselines, not an evaluation | Remove |
| "STATUS: PASS (Ed25519 digest verified)" | UI | Typed string | Real result |
| "Shield cannot be overridden" enforced "prior to task dispatch and route execution" | UI | Destination only | Fix W5-3 |
| "Open `http://<server-ip>:8000`" | `docs/deployment.md` | The client is hard-coded to 127.0.0.1 | Fix P3-7.2 |
| "mathematically principled", "Anti-Vibe-Coding Operator Console" | `SUMMARY.md` | Marketing wording | Delete `SUMMARY.md` |
| "Atmospheric drift carries chemical plume eastward", "SV Road corridors" | Brief copy | Invented scenario text | Replace with scenario facts |

## 9. Why 24 passing tests missed all of this

| Test | What it does instead of testing the behaviour |
|---|---|
| `test_walk_ten_beats` | Sets `pos` by hand to skip flight, forces `known_plume[22, 32] = 0.85`, asserts a DELIVER task exists but not that it was assigned |
| `test_ten_minute_smoke_mission` | Asserts no crash, valid chain and `expected_aid >= 0.0`. Passes with 0 detections and 0 aided |
| `test_1000_explanation_fidelity` | Checks a template against its own inputs |
| `test_foresight_rollout_classifier` | Feeds `base_aid` constants and asserts VALUE |
| `test_api_zones_generate_offline_check` | Accepts both outcomes |

## 10. The session's focus list

| Asked to check | Result |
|---|---|
| KPI values that do not follow Foresight | Follows it, but Foresight is a constant (P2-A1, W4-1) |
| Decision kinds that do not match state changes | Four cases log changes that never happened (P2-A2) |
| Raw enum text in the log | Throughout, and events never reach the UI (P2-A3) |
| Simulation running before a mission | Paused on start, bypassed by Play and by injection (P2-A6) |
| Agents not visible | Unreadable in 3D; two type and unit bugs (P2-A5) |
| Firewall called cryptographic, MIL-STD | Neither claim exists any more (P2-A10a, b). Other false claims do (section 8) |
| Devanagari spelling | Correct. The font is not loaded (P2-A10c) |

## 11. One-page summary, by severity

**Critical: the core claims are not real.**

1. **Foresight is not a forecast.** Plans are two typed constants plus noise, and it ignores the world (W4-1, W4-3). CRN is not implemented (W4-2). KPI, TTI and escalation all inherit this.
2. **Evidence is an artefact.** +2.50 is the constant minus zero, with 0 survivors aided by any policy, and it is shown as five wins (W-EVAL-1, beat 10).
3. **Explanations contain invented numbers,** and the fidelity test cannot catch it (W6-1, W6-2).
4. **"Ed25519 verified" is a typed string.** No run has ever been signed (W6-4, C7).

**Critical: the mission does not run.**

5. **Search cannot find anything.** The belief map starts at zero, so 0 detections in 30 minutes (W0-5, W2-4), and SEARCH is one flight to a quadrant centre (W2-1).
6. **Nothing can be delivered.** DELIVER needs a capability no agent has (W2-6). Survivors aided has never been above 0.
7. **A false shield trigger grounds scout-2 at launch** (W5-2), and three agents run flat beside the base (W3-3).

**High: safety and robustness.**

8. Hazard never reaches 0.5 and wind does not move the plume at 1× (W0-6), so no-fly never exists.
9. The shield checks destinations, not routes (W5-3).
10. Crashes and silent failures: `NameError` on aftershock (Crash-1), no-fly polygon (P3-5.6), override always refused (P3-5.7), `keygen`.
11. Scheduled events fire twice, or never after one injection (W0-7). Speed is squared and a second tab doubles the rate (P3-5.11, Run-1). Path traversal (Sec-1).
12. Leases never expire (W3-4); decision kinds record changes that did not happen (P2-A2); mission confirmation does not exist (W1-2).

**Medium: the console misleads.**

13. Fabricated visuals and readouts: ghost futures, building inspection, escalation preview, Brief roster (P2-B2.1, P3-5.5, P3-5.8, P2-C1).
14. Controls that do nothing: seed, family, judge mode, policy, zone, cell size (P3-J, P3-0a, P3-1.2).
15. No Pareto plot (C5), no event rows (P2-A3), agents unreadable (P2-A5), targeted injection broken (P3-5.3).
16. Accessibility and type rules: contrast, reduced motion, Mono on prose, sizes under 12 px (A11Y-1, P2-B3.2).

**Holds up:** hash chain and tamper detection, replay determinism with identical inputs, radio graph, A* search, regret ordering, shield and workstream isolation, coordinate transforms, Mumbai basemap and range requests, no external requests, the design gate.

**Counts** (all status rows in sections 2 to 7): 148 rows: 16 works, 67 partial, 20 stub, 10 missing, 35 broken.

### Proposed split

**0.2 is too large for one session.** It now includes writing Foresight, which the plan assumed existed. Recommended split, in order:

| Session | Scope | Rows |
|---|---|---|
| **0.2a Honest world loop** | Belief prior, Bayesian scans, sweeps and task completion, verification without truth, DELIVER, energy and recharge, spec bands and I4, plume and wind, event dispatch, leases, crashes, speed, single loop, Sec-1, mission submit and confirm, event schema | W0-3, W0-5 to W0-7, W2-1, W2-4, W2-6, W3-2 to W3-4, W5-1 to W5-3, W-CORE-1, Crash-1, Sec-1, Run-1, W1-2, P2-A6, P3-5.3, P3-5.6, P3-5.7, P3-5.11 |
| **0.2b Real Foresight** | Rollouts over belief, CRN, candidates, full classifier, TTI, policy applied, escalation manager, templates from records, a real fidelity test, signing, `replay`, `keygen`, `doctor`, schema version, tests without teleports | W4-1 to W4-5, W5-4, W6-1, W6-2, W6-4, W6-5, W-CORE-2, P2-A2, P2-A7, P3-0a, section 2 |
| **0.3 Front end, close M0** | Agents readable, event rows and display names, parsed phases and confirm, Pareto plot, real `verify-log` status, remove fabricated visuals, Mono and size sweep, contrast and motion, Devanagari font, WebGL fallback, dead code | C1 to C7, P2-A3, P2-A5, P2-B2.1, P2-B3.x, P2-C1 to P2-C3, P3-5.5, P3-5.8, P3-7.3, A11Y-1, Dead-1 |

**Stop showing the evidence now.** Remove the evidence numbers in 0.2a and show `No valid evaluation yet`, with the real one in M5. It is the riskiest thing in the repository for a reader who trusts it, and one small change removes the risk.

**The rest stays where the plan has it.** VoI and shedding can move to M5 with the label removed from the UI. Zones feeding the sim stay in M2 (2.1), which means M0's exit criterion needs to accept the synthetic grid until then.

## 12. Where each finding stands after M0 (23 December 2026)

The rows above are kept as they were found. This table follows the numbering of section 11.

| # | Finding | Now | Evidence |
|---|---|---|---|
| 1 | Foresight is not a forecast | fixed | `samanvay/w4`, `tests/test_foresight.py` |
| 2 | Evidence is an artefact | removed, real one in M5 | `evaluate` and the Review stage say there is no valid evaluation |
| 3 | Invented numbers in explanations | fixed | `tests/test_records.py` checks every number against the record |
| 4 | Signature was a typed string | fixed | `verify-log`, and the checks shown in Review |
| 5, 6 | Search and delivery cannot work | fixed | Ten full missions in `docs/milestones/M0.md` |
| 7 | False shield trigger at launch | fixed | `tests/test_shield.py` |
| 8 | Smoke never closes an area, wind does nothing | fixed | `tests/test_physics.py` |
| 9 | Shield checks only destinations | fixed | Property test over whole routes |
| 10 | Crashes and silent failures | fixed | `tests/test_mission.py`, `tests/test_cli.py` |
| 11 | Events twice, speed squared, path traversal | fixed | `tests/test_simulator.py`, `tests/test_server.py` |
| 12 | Leases, decision kinds, confirmation | fixed | `tests/test_mission.py` |
| 13 | Fabricated visuals | removed | Real ghost futures are session 2A |
| 14 | Controls that do nothing | seed, zone and policy work; judge mode, family and cell size removed | `tests/test_server.py`, screenshots |
| 15 | No Pareto plot, no event rows, unreadable agents | fixed | `docs/screens/M0` |
| 16 | Contrast, motion, type sizes | fixed in the tokens and components; a screen reader pass is still to do | session 2B |

## 13. Final state after M7 (23 December 2026)

| # | Finding | Now | Evidence |
|---|---|---|---|
| 2 | Evidence is an artefact | replaced by a real evaluation | `docs/preregistration.md`, `public/evidence.json`, `scripts/readme_results.py` |
| 13 | Fabricated visuals | the map shows the routes of the marked plan and where a future loses an agent, both from the forecast | `tests/test_foresight.py` |
| 14 | Judge mode, families and rivals that did nothing | walkthrough, four families, compare mode with real rivals | `e2e/console.spec.ts`, `docs/screens/final` |
| 16 | Accessibility | automatic WCAG 2.1 AA checks pass on every surface in both themes tested. Nobody has used a screen reader | `e2e/` |

Not brought back: building inspection and the city damage ranking. Their numbers were invented and there is no source for real ones. The map also has no marker where an aftershock hits; the log names the cell.
