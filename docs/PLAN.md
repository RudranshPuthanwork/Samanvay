# SAMANVAY v3: portfolio build plan

This is the build plan for Claude Code. `CLAUDE.md` points here. It replaces the hackathon framing. Work **one milestone at a time** (section 9). At the end of each milestone, run the `milestone-report` skill, stop, and wait for my approval before starting the next one. Start every milestone in plan mode and show me the plan before editing.

---

## 0. The new goal

SAMANVAY is no longer a hackathon entry. It is the flagship project on my resume and portfolio, and it will be read by recruiters, engineers and university admissions reviewers. The quality bar is "a senior engineer would be comfortable putting their name on it":

- Everything that is shown works, is tested, and is honest about what it is (a simulation, with stated parameters).
- Anyone can try it in a browser from one link, with no installation.
- The engineering is visible: clean repository, CI, tests, typed code, reproducible results, clear docs.
- The interface is distinctive and calm, and does not look AI-generated.

"Perfect" in this prompt means: every item in the definition of done (section 10) passes, with evidence. Never report something as done without running it.

The architecture spec `SAMANVAY_EL05_Architecture_v2_0.md`, `DESIGN.md`, and the Phase 2 and Phase 3 specs (`docs/phase2.md`, `docs/phase3.md`) still apply unless this prompt changes them. The hackathon-only constraints are lifted: there is no 32-hour budget, no team-of-four split, and items the spec marked Should or Could are now in scope where this prompt says so.

### Rules that carry over unchanged

- The six design bans: no rounded corners, no purple or neon, no random words, no random SVGs or icons, no useless sidebars or pages, no three-card layouts. Plus every tell in DESIGN.md and `slop-check.mjs`.
- No fabricated numbers, results, citations or capabilities. Every figure comes from code that ran.
- Simulated things are labelled as simulated. Injected events show their origin.
- Never run servers in the foreground. Timeouts on every command and network call. Slow jobs run in the background with a log file.
- Anything I must install or do manually goes in a "Needed from you" list with exact steps for Windows 11 and PowerShell.

---

## 1. Milestone 0 first: audit and stabilise (no new features)

1. Read the whole repository and the spec. Run every command: `serve`, `run`, `replay`, `evaluate`, `doctor`, `scenario`, `verify-log`, `keygen`, the test suite, the build, the design gate.
2. Write `docs/audit-v3.md`: one table row per spec item (W0 to W6, C1 to C7, every Phase 2 and Phase 3 item) with status **works / partial / stub / missing / broken**, the evidence (test name, command output, screenshot), and the fix needed.
3. Fix every broken and stub item before anything else. Delete dead code. Remove every claim in docs that is not true.
4. Exit criterion: all existing features work end to end on the demo script (spec §17), the test suite passes, the design gate passes.

---

## 2. Product surfaces

Each surface has a clear job. Nothing else gets added.

### 2.1 Console (exists: Strategic, Brief, Operate, Review)

Finish and polish everything from Phase 2 and Phase 3. Specifically confirm the Mumbai strategic view, zone picker, targeted injection, agent focus, escalation preview, time scrubber, ghost futures, belief contours, wind field, trails and radio arcs all work and are driven by real state.

### 2.2 Compare mode (new, high value)

Split view: the same scenario, seed and injected events, run by SAMANVAY on the left and a chosen baseline (B1, B2 or B3) on the right, with one shared clock and synchronised cameras. Live counters under each side: expected aid, survivors aided, P1 failures, duplicated work, agent losses, escalations. A difference strip under both shows where the runs diverged, with a click-through to the decision that caused it. This is the single clearest way to show what the system does better, and where it does not.

### 2.3 Walkthrough mode (new)

A guided run of the ten demo beats in spec §17 for a first-time visitor. Each step has one or two sentences of caption, the camera framing, and Next and Back controls. Events are visibly marked as injected for the walkthrough. Every response is still computed live. The visitor can leave the walkthrough at any step and keep operating. This replaces any generic product tour (none is allowed).

### 2.4 Lab (new)

- **Scenario editor**: place the epicentre, paint rubble, water and no-fly cells, place hidden survivors with urgency (lab mode only, clearly labelled as ground truth), set wind, schedule events. Save and load as the spec's `ScenarioManifest` JSON, validated by the same schema.
- **Fleet builder**: change the agent roster and add an agent type through the plugin interface (spec §5.5), including the `inspection_crawler` example, and see it immediately receive tasks it is capable of. This is the extensibility proof.

### 2.5 Results (Review stage, extended)

Driven only by `registry.jsonl`. Per scenario family: paired differences with 95% intervals against every baseline, the USP metrics (escalation precision, value-misaligned autonomy), the robustness suite results, the misspecification experiment, and every row where SAMANVAY loses. Each chart has a "how this was computed" note and the commit hash of the frozen evaluation. Results download as CSV.

### 2.6 Case study (new, the only page outside the app)

One long-form technical article at `/case-study`, written in the style of an explorable explanation, not a marketing page. No hero banner, no feature grid, no testimonial, no call-to-action buttons. Sections, each with one small interactive figure that uses the real Python code (through the browser runtime in section 3):

1. The problem in one paragraph, and the question the system answers: which decisions should a machine make alone.
2. Belief versus truth: an interactive Bayesian search update (scan a cell, watch the posterior change, including a false alarm).
3. The regret auction: step through bids for a small task set and see why regret ordering beats cheapest-first.
4. Foresight: run the 64 rollouts with common random numbers, see the paired difference and its interval.
5. Fact or value: move two plans on a Pareto plot and watch the classifier switch between FACT, VALUE and keep-current.
6. Leases under silence: a timeline showing a silent agent's task held, expiring, and reconciled.
7. The flight recorder: edit one record in a short hash-chained log and watch the chain break and the signature fail.
8. Results and limitations, from the registry, including what the system does not claim (spec §13.3).

Long-form typography: IBM Plex Serif for body text (add `@fontsource/ibm-plex-serif`, body only), Plex Sans for headings and UI, Plex Mono for numbers. Text column about 68 characters wide, figures break out wider. All other design rules apply.

---

## 3. Runtime modes and the public link

The most important portfolio feature: **a reviewer clicks one link and the real system runs in their browser.**

1. **Local full mode** (exists): FastAPI plus the Python package, Mumbai tiles served locally, offline.
2. **Browser mode** (new): run the same Python package inside the browser with Pyodide in a Web Worker. One source of truth: do not reimplement the planner in TypeScript. Steps:
   - Verify each runtime dependency against the Pyodide package list for the pinned Pyodide version (numpy, scipy, pydantic, cryptography). Anything unavailable (for example OR-Tools) is local-only, and the UI says so where it applies (the B3 baseline).
   - Replace the WebSocket transport with a message channel to the worker behind the same message types (spec §5.3.8), so the UI code does not care which mode it is in.
   - Measure rollout speed in the browser. If it is too slow, reduce N for browser mode and show the value in the Foresight panel. Never hide it.
   - Boot state shows real progress ("loading Python runtime, 14 of 31 MB") and a working fallback to Replay mode if boot fails.
3. **Replay mode** (new): pre-recorded signed runs played back from their decision logs, with `verify-log` running in the browser. Used as the fallback and for phones.
4. **Deep links**: the URL encodes surface, zone, scenario, seed, speed and the injected-event list, so any run can be shared and reproduced exactly.
5. **Deployment on Vercel** (decided; record it as an ADR):
   - The hosted site is a **static Vite build** deployed to Vercel through the Git integration (push to GitHub, Vercel builds). Production deploys happen only on a tagged release or when I approve; every pull request gets a preview deployment.
   - **No Python server on Vercel.** The hosted version runs the planner in the browser (Pyodide) and in Replay mode. Do not move the FastAPI WebSocket server to Vercel Functions. Local full mode keeps FastAPI.
   - `vercel.json`: framework Vite, explicit build command and output directory, SPA rewrites for client routes (`/app`, `/case-study`, deep links) that exclude static asset paths, long-lived immutable cache headers for hashed assets, and a content security policy that allows only the origins actually used (self, the Pyodide source, the tiles host). Test the CSP against the production build, not the dev server.
   - **Large files**: GitHub rejects files over 100 MB, and Vercel limits CLI source uploads (100 MB on Hobby). Do not commit `mumbai.pmtiles` or recorded runs over a few MB. Host the PMTiles file on object storage that supports HTTP range requests and CORS (Vercel Blob, Cloudflare R2 or similar). **Verify range-request support with a real request** before choosing, record the choice in an ADR, and give me the exact account and upload steps in "Needed from you".
   - **Pyodide assets**: pin one stable Pyodide release and verify that numpy, scipy, pydantic, pydantic_core, cryptography, shapely and pyproj are in that release's package list (they are listed in the current development docs; ortools is not). Decide in an ADR between loading the pinned release from its CDN and self-hosting only the needed packages; measure the download size of each and pick the smaller cold start that fits the limits.
   - Environment: no secrets are needed for the static site. If any appear later, they go in Vercel project environment variables, never in the repository.
   - After each production deploy, run the end-to-end smoke suite in CI against the deployed URL and post the result in the release notes.
6. **Phones**: on narrow screens, the app opens Replay mode read-only with the map and the decision log, and the case study reads well. Operating the swarm stays a desktop experience, and the phone layout says so plainly.

---

## 4. Engineering quality (visible in the repository)

- **Layout**: `samanvay/` (Python package), `web/` (console and case study), `paper/`, `docs/` (with `docs/adr/`), `scripts/`, `tests/`, `bench/`. Remove leftovers.
- **Python**: type hints everywhere, `mypy --strict` clean on `core`, `w2`, `w4`, `w5`; `ruff` lint and format; no debug prints.
- **TypeScript**: strict mode, ESLint, Prettier, no `any` without a comment explaining it.
- **Tests**: pytest and Hypothesis for everything listed in the spec (§10.6 invariants, auction feasibility, reserve monotonicity, firewall, fidelity, replay determinism, smoke mission); Vitest for UI logic (message reducers, coordinate transforms, deep-link encoding); end-to-end tests with Playwright that run **in CI only** (no local browser install needed on my machine) for the walkthrough, an escalation, compare mode and the browser runtime boot. Coverage report published in CI with a stated target (at least 85% on `core`, `w2`, `w4`, `w5`, `w6`).
- **Benchmarks**: `bench/` with reproducible timing of the auction, A*, one Foresight epoch and the relay search, run on stated hardware. Results feed the scalability section (spec §20) and replace every `[ESTIMATE]` with a measurement or keep the label.
- **Reproducibility**: `Dockerfile` and `docker compose up` give the full local mode in one command. `make` or `just` targets for common tasks. Pinned lock files.
- **CI** (GitHub Actions): lint, type check, unit and property tests, design gate, build, end-to-end tests, the smoke mission. Deployment is Vercel's Git integration (previews on pull requests, production on tag or approval), not a custom deploy job.
- **Repository hygiene**: `README.md`, `LICENSE` (choose MIT or Apache-2.0 in an ADR; note that OpenStreetMap data is ODbL and attribute it), `CONTRIBUTING.md`, `CHANGELOG.md`, semantic versioning, conventional commit messages, a `CITATION.cff`.
- **ADRs**: turn spec §3 (RD-1 to RD-8) and every new decision (Pyodide, hosting, licence, deck.gl and MapLibre) into short ADRs in `docs/adr/`.
- **Security**: content security policy on the hosted site, the local server bound to 127.0.0.1, size caps on every uploaded or loaded file, schema validation on every message.

---

## 5. Evaluation becomes the centrepiece

Implement spec §10 and §13.2 completely:

- Families F1 to F4, baselines B0 to B3 (B3 local only), tuning on F1 seeds 0 to 49 only, a frozen git tag, held-out seeds, paired statistics with bootstrap intervals, Wilcoxon with Holm correction.
- The USP study (spec §7.3 and §10.5) with the three simulated operator profiles, comparing SAMANVAY's classifier to E-thr and E-util.
- The 1,000-run robustness suite and the misspecification experiment.
- Pre-registration: commit the targets in `docs/preregistration.md` before the held-out runs and do not edit them afterward. Report every result against them, including misses.
- Every figure in the app, the case study, the README and the report is generated from `registry.jsonl` by a script. Nothing is typed by hand.

---

## 6. Technical report

`paper/` with an 8 to 10 page report (LaTeX or Typst) in a standard two-column research style: abstract, problem, related work, method, evaluation, results, limitations, future work. Figures generated from the registry. **Every citation is verified against the original source before it goes in** (the spec's reference list carries `[VERIFY]` flags; resolve each one or drop it). Build the PDF in CI and link it from the README and the case study.

---

## 7. Optional extensions (only after section 10 passes for everything above; ask me first)

1. **Decentralised planner**: consensus-based bundle allocation (CBBA, Choi, Brunet and How 2009) as a selectable planner, evaluated against the centralised auction under comms loss. This turns the spec's biggest stated limitation into a measured comparison.
2. **Robot integration path**: a ROS 2 adapter implementing the three-method `AgentAdapter`, demonstrated with PX4 software-in-the-loop under WSL2. Tell me the honest setup cost on Windows before starting.

---

## 8. Visual and UX bar (in addition to DESIGN.md)

- WCAG 2.1 AA: contrast, full keyboard operation, visible square focus, screen-reader labels on controls, `prefers-reduced-motion` respected.
- A keyboard shortcut sheet opened with `?`, text only.
- Loading, empty, error, offline and disconnected states for every surface, written as plain facts.
- Error boundaries so one failed panel never takes down the console.
- Performance: Operate at 60 fps on my laptop with all layers on; the case study's first view loads quickly on a normal connection (measure and report it).
- Light theme passes contrast checks; the dark theme remains the default.
- Re-run the full design audit with screenshots of every surface at 1920 × 1080, 1366 × 768 and a phone width. I review them by eye.

---

## 9. Milestones (stop and report after each)

| # | Milestone | Exit criterion |
|---|---|---|
| M0 | Audit and stabilise | `docs/audit-v3.md` all green or explicitly cut by me |
| M1 | Engineering foundation | CI green, Docker one-command run, typing and lint clean, coverage reported |
| M2 | Console complete | Every Phase 2 and Phase 3 item works with evidence |
| M3 | Compare, Walkthrough, Lab | All three work end to end with tests |
| M4 | Browser runtime, Replay, deep links, Vercel deploy | The Vercel production URL runs the real system in a fresh browser profile; PMTiles load by range requests from the chosen storage |
| M5 | Full evaluation and Results | Registry complete, preregistered targets reported, results surface live |
| M6 | Case study | All eight interactive figures run real code |
| M7 | Report and release | PDF in CI, README finished, v1.0.0 tagged |

---

## 10. Definition of done (report pass or fail with evidence for each)

- [ ] Every feature on every surface was exercised and works; `docs/audit-v3.md` reflects the final state
- [ ] The public link opens and runs a mission in a fresh browser, and falls back to Replay if Python fails to load
- [ ] Deep links reproduce a run exactly
- [ ] CI green on main: lint, types, unit, property, end-to-end, design gate, smoke mission, build
- [ ] Coverage targets met and published
- [ ] `docker compose up` works on a clean machine
- [ ] All evaluation figures come from the registry; preregistered targets reported, including misses
- [ ] The report PDF builds in CI; every citation verified
- [ ] Design gate passes; screenshots at three widths reviewed; WCAG 2.1 AA checks pass
- [ ] Nothing in the README, case study, report or UI claims more than the code does
- [ ] "Needed from you" list is empty or every item is done

Start with M0. Read everything, run everything, write the audit, and show it to me before fixing anything large.
