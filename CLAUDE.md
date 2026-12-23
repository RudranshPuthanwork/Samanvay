# SAMANVAY

Offline-capable mission orchestration for a heterogeneous robot and drone swarm (simulation). Flagship portfolio project. The specification is `SAMANVAY_EL05_Architecture_v2_0.md`. The build plan and milestones are in `docs/PLAN.md`; the visual and map interaction details are in `docs/phase2.md` and `docs/phase3.md`; what is left for the owner is in `docs/SESSIONS.md`. Milestones 0 to 7 are built. Visual rules are in `DESIGN.md`.

## How to work here

- One milestone at a time from `docs/PLAN.md`. Start each in plan mode, show the plan, wait for approval. Finish with the `milestone-report` skill and stop.
- Understand existing code before changing it. No rewrites of working components without a stated reason.
- Never report a feature as working unless you ran it. Say "built, tested", "built, untested", "partial" or "not started".
- Run servers and watchers in the background (`run_in_background`), then check them with a request. Never block on `serve` or `npm run dev`.
- Put timeouts on network calls. Slow jobs (evaluation, robustness suite, OSM import) run in the background and write a log under `logs/`.
- Anything the owner must install or do by hand goes in a "Needed from you" list with exact Windows 11 PowerShell steps.
- Commit in small, conventional commits. Never push to GitHub: the owner does that by hand, and `.claude/settings.json` denies it. Do not deploy to Vercel production without asking.

## Session protocol (every session)

Start: read `CLAUDE.md`, `docs/PLAN.md`, `docs/HANDOFF.md`, `docs/status.md`, and only the spec, phase and milestone-report sections the session prompt names. Use plan mode, show the plan, wait for approval.

During: stay inside the session's scope. If you find a problem outside it, add it to `docs/HANDOFF.md` under "Found, not fixed" and carry on.

End: run the checks that apply to what changed (`pytest -q`, `npm run check:design`, `npm run typecheck`, `npm run build`, `ruff`, `mypy`). Update `docs/status.md` (built and tested, built and untested, partial, not started). Overwrite `docs/HANDOFF.md` with: what was done, what is next, decisions made, found-not-fixed, "Needed from you". Commit with a conventional message. Do not push and do not deploy. Stop.

## Commands (keep this section accurate as the repo changes)

- Python env: `.\.venv\Scripts\Activate.ps1` (Windows). Python 3.11. Install from `requirements.lock`.
- Serve locally: `python -m samanvay serve` (background only). Options `--zone`, `--seed`, `--port`.
- One mission without the console: `python -m samanvay run --zone bandra --seed 7`
- Tests: `pytest -q -n 4` ; type check: `mypy` ; lint: `ruff check . && ruff format --check .` ; import rules: `lint-imports`
- Web: `npm run build` (runs the design gate first), `npm run check:design`, `npm run typecheck`, `npm run lint`, `npm test`. `node scripts/slop-check.mjs <file> ...` checks only the named files
- Evaluation: `python -m samanvay evaluate main|stress|random|crawler` (only at the tag `eval-freeze`, hours), then `evaluate summary --registry results/registry.jsonl --out public`. `evaluate recheck` compares a sample with the current code. Never edit `docs/preregistration.md` or move the tag
- Generated from the results, never typed: `python scripts/readme_results.py`, `python paper/build.py`
- Website: `npm run build:site`, `npm run site` (port 4173), `npm run test:e2e`, `node scripts/check-runtime.mjs python`
- After a message format or planner change: `python -m samanvay article`, `python scripts/record_missions.py`
- Timing: `python bench/run.py` on an idle machine
- Log integrity: `python -m samanvay verify-log <run.jsonl>` and `python -m samanvay replay <run.jsonl>`
- Machine check: `python -m samanvay doctor`
- Zone grids: `python scripts/build_zone_grids.py` (needs `pmtiles` and `mapbox-vector-tile`, not in the lock)

## Architecture rules that must not break

- The planner is frozen: a change to `core`, `sim`, `run` or `w1` to `w6` that changes a decision makes the published results stale. Ask the owner first.
- `samanvay.core.truth` (TruthWorld) is imported only by `samanvay.sim` and `samanvay.eval`. Planning modules see `BeliefState` only. Enforced by import-linter and a pytest.
- W1 to W6 import `samanvay.core` and never each other. `samanvay.run` wires them.
- The safety shield (W5) shares no code with W2 or W4.
- Explanations come from templates filled from DecisionRecords. No LLM anywhere in the system, and no LLM provider client in any dependency list. Any learned model is written from scratch in NumPy.
- Decision kinds and message types match the frozen schemas. Changing a schema means a version bump and updated tests.
- The UI never computes a decision. Every number it shows comes from a server or worker message, or from `public/evidence.json`, which `evaluate summary` makes from the registry.
- Hosted version (Vercel) is static: Pyodide in a Web Worker plus Replay mode. No Python server on Vercel.

## Design rules (full list in DESIGN.md; the hook in .claude/hooks enforces the scriptable ones)

- The look: a white and grey model of the city, the mission area in slate blue. The 3D map is the hero, the interface round it is solid and square.
- No rounded corners, no shadows, no gradients in the interface, no blur or glass.
- No purple, violet, indigo, magenta, and no neon colours. One blue (`accent`, `action`) marks what is chosen and the one main button. Amber (`attention`) means a human is needed or a report is not settled. Red means danger. Colours come from the tokens and `src/map/palette.ts` only.
- No icon libraries (Lucide, Heroicons, Phosphor, Font Awesome, Radix icons), no emoji, no decorative SVG. Graphics are map symbols drawn in code and data charts.
- No sidebars, no burger menus, no useless pages, no three-card layouts. One headline on the first screen, no marketing copy.
- Every visible word is a spec term, a unit, a number, an identifier, or template output. No marketing words.
- Sentence case. No uppercase labels, no wide letter-spacing. Plex Mono only for hashes and code, tabular Plex Sans for numbers. Plex Serif only for body text in the case study.
- Motion only where it encodes state. Respect reduced motion.

## Honesty rules

- No invented numbers, citations or capabilities in code, UI, docs, README or the report.
- Simulated things are labelled as simulated. Injected events show their origin.
- Parameters are labelled ASSUMPTION, ESTIMATE, POLICY or TARGET as in the spec until measured.
