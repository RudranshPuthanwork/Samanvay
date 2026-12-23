# SAMANVAY: Claude Code sessions

M0 is built, along with most of M1 and M2. This file lists what remains: one check on your PC, then 19 sessions, then 2 optional ones. Each session fits in one Claude Code context window. The old prompts for finished sessions are in git history.

## How to run any session

```powershell
cd D:\Samanvay
git status
claude
```

1. `git status` should say the working tree is clean. If it does not, commit or ask Claude Code what changed.
2. Type `/model` and pick the model named for the session. Press Shift+Tab until the mode shows plan mode.
3. Paste the prompt. Read the plan. Ask about anything you could not explain to someone else. Then approve it.
4. When it finishes, look at the app yourself, then run `/clear` before the next session. `docs/HANDOFF.md` and `docs/status.md` carry the memory between sessions.
5. Push to GitHub yourself. Claude Code is blocked from pushing by `.claude/settings.json`.

**Which model.** Opus for logic that spans many modules, statistics, the browser runtime and research writing. Sonnet for well-defined work: screens, configuration, documents. If Sonnet fails at the same fix twice, switch with `/model opus` for that fix.

**If a session runs out of room,** tell it: `Stop here. Update docs/HANDOFF.md with exactly what is done and what is left, commit, and stop.` Then `/clear` and paste: `Continue the session described in docs/HANDOFF.md.`

**Three habits that catch most problems**

- Ask `Show me the test that would fail if this were wrong.`
- Ask `What did you not check?`
- After each session run `python -m samanvay doctor` and play one mission.

## Overview

| Session | Model | What | Needs you |
|---|---|---|---|
| **0** | you, then Sonnet | Check M0 on your PC | Your eyes and your graphics card |
| **M1** 1 | Sonnet | Coverage, browser test, licence, decision records | Create the GitHub repository and push |
| **M2** 2A | Opus | Real ghost futures, damage inspection, clearer map | |
| 2B | Sonnet | Accessibility and polish, close M2 | Look at the screens |
| **M3** 3.1 | Opus | Compare mode | |
| 3.2 | Sonnet | Walkthrough mode | |
| 3.3 | Opus | Lab backend | |
| 3.4 | Sonnet | Lab front end, close M3 | |
| **M4** 4.1 | Opus | Python in the browser | |
| 4.2 | Sonnet | Replay mode, deep links, phone layout | |
| 4.3 | Sonnet | Vercel, close M4 | Vercel and storage accounts |
| **M5** 5.1 | Opus | Scenario families, baselines, targets written in advance | |
| 5.2 | Opus | Held-out runs and statistics | Laptop on for hours |
| 5.3 | Sonnet | Results view, close M5 | |
| **M6** 6.1 | Opus | Article text and figure contracts | |
| 6.2, 6.3 | Sonnet | Eight interactive figures, close M6 | |
| **M7** 7.1 | Opus | Technical report with checked citations | |
| 7.2 | Sonnet | Final README, accessibility, screenshots | |
| 7.3 | Opus | Final audit and v1.0.0 | Approve the release |
| Optional 8.1, 8.2 | Opus | Decentralised planner, ROS 2 | WSL2 for 8.2 |

Run them in order. If time is short, the strongest path is 0, 1, 2A, 3.1, 5.1, 5.2, 5.3, then M4.

---

## Session 0 (Sonnet): check M0 on your PC

Do these first, by hand:

```powershell
cd D:\Samanvay
.\.venv\Scripts\Activate.ps1
pip install -r requirements.lock
npm ci
npm run build
python -m samanvay doctor
python -m samanvay serve
```

Open `http://127.0.0.1:8000`. Choose Vile Parle West, seed 5, press Load scenario, Check the objective, Confirm and start. At about 02:29 on the mission clock it should ask you to choose between more aid and less risk. For the frame rate, press F12, then Ctrl+Shift+P, type `frame rendering stats` and press Enter. Note the number while a mission runs in 3D.

Then open Claude Code and paste:

```
Session 0. M0 was built on Linux and has never run on this Windows machine. Do not add features.

Run every check in CLAUDE.md under Commands, then python -m samanvay doctor, then two full missions with python -m samanvay run (vile_parle_west seed 5 and dharavi seed 7), and verify-log and replay on both logs. Compare the survivor counts with the table in docs/milestones/M0.md: they should match exactly, because a seed fixes the whole run. If they differ, find the first decision that differs and explain why before changing anything.

If Docker is installed, build and run compose.yaml and check /health and a mission in the browser. If not, leave it listed as untested.

The frame rate I measured in 3D is: <number>. My comments after using the app are: <your comments>.

Fix only what is broken on Windows, each with a test. Update docs/status.md: move what now works from "built and untested" to "built and tested". End with a list of anything in docs/milestones/M0.md that you could not confirm.
```

---

## M1: engineering foundation

Layout, strict typing, lint, 210 Python tests, 16 console tests, the container files and a CI workflow already exist.

### 1 (Sonnet): coverage, browser test, licence, decision records

```
Session 1. Read docs/PLAN.md section 4 and docs/status.md. Keep the current folder layout: src/ stays where it is, and no code moves.

Add: (a) coverage for the Python tests, reported per package, with a target of 85 percent on core, w2, w4, w5 and w6. Where a package is below it, add tests for behaviour that matters, not for lines. (b) A Playwright test that starts the real server, loads Vile Parle West seed 5, starts the mission at 20x, answers the escalation from the keyboard, ends the mission and checks that Review shows all three log checks passed. Run it here and as a separate CI job. (c) A full 30 minute mission in CI that fails on any shield violation or replay difference. (d) docs/adr/0001 to 0008 for the original decisions in spec section 3, one short page each, and stubs for hosting and Pyodide marked "decided, details in M4". (e) LICENSE, explaining MIT against Apache-2.0 to me before you pick, with a note that map data is ODbL. (f) CONTRIBUTING.md, CHANGELOG.md, CITATION.cff.

If a test finds a real bug, fix it, keep the test and list it in docs/milestones/M1-bugs.md. Then run the milestone-report skill for M1 and stop. I will push and read the first CI run myself.
```

After it: create the GitHub repository, push, and open the Actions tab. If a job is red, paste its log into Claude Code and ask for the cause before the fix.

---

## M2: console complete

Zones, the city map, the 3D renderer, the flat fallback, wind and closed zones, operator orders, look back, Brief and Review already exist.

### 2A (Opus): ghost futures, inspection, clearer map

```
Session 2A. Read docs/phase2.md B2, docs/phase3.md section 5, spec section 6.5, docs/adr/0009 and samanvay/w4.

1. Real ghost futures. Foresight simulates 64 futures but sends only outcomes and planned routes. Send where agents ended up: for each candidate plan, a capped sample of futures showing each agent's path to the point where it was lost or the horizon ended. Bump the schema, keep the message small and report its size. Draw them as thin faint lines for the marked plan only. If they add nothing the routes do not already show, tell me and leave them out.
2. Damage must not be confused with belief. In 3D, belief shading over standing buildings looks like the rubble colour. Fix it so that a first-time viewer can tell them apart in both themes, and write the rule in DESIGN.md.
3. Inspection. Clicking a building shows what the base knows: mapped or estimated height, cells known to be fallen, chance of a survivor there, last look and by whom. Everything comes from the server's belief state and never from the truth. Add a test that the reply does not change when only the hidden truth changes.
4. An event marker where an aftershock hit, and an operator choice of epicentre on the Brief stage that goes into the scenario and the run log, so that replay still works.

Add tests for each. Measure forecast time before and after. It must not get more than 10 percent slower.
```

### 2B (Sonnet): accessibility and polish, close M2

```
Session 2B. Read DESIGN.md, docs/phase2.md section C and docs/PLAN.md section 8.

Walk every screen in both themes at 1920x1080 and 1366x768 and fix what is unclear to someone seeing it for the first time. Then accessibility to WCAG 2.1 AA: run axe through Playwright, do a full keyboard-only mission, check focus order and visible focus, screen reader names for the map, chart and log updates, and reduced motion. Keep percentages from wrapping between the number and the sign. Check long text, a dropped connection, a missing map file, a second browser tab and a mission with one survivor (Colaba seed 7).

Add a "?" shortcut that opens a plain text list of the keyboard shortcuts. No new features beyond that. Run design-reviewer and evidence-auditor, fix must-fix items, save screenshots to docs/screens/M2, then run the milestone-report skill for M2 and stop.
```

---

## M3: compare, walkthrough, lab

### 3.1 (Opus): compare mode

```
Session 3.1. Read docs/PLAN.md section 2.2, spec section 10.2 and docs/adr/0010. The baselines do not exist yet: write them in this session as separate policies behind one interface, each with its own tests, and check that B0 to B2 really behave as spec section 10.2 describes and share no planner code that would hide a difference. Build Compare mode: two independent engine instances run the same scenario, seed and injected-event list (events are applied by sim time to both), with one shared clock and synchronised cameras. Baselines B0, B1, B2 selectable (B3 only if OR-Tools is available locally; say so in the UI when it is not). Live counters per side (expected aid, survivors aided, P1 failures, duplicated work, agent losses, escalations). A divergence strip finds the first decision where the runs differ and lets the user click through to it on both sides. Determinism tests: identical seeds and events give identical results on both sides when the policy is the same.

Backend and a minimal view only; polish comes later. Keep CPU use sane and measure frame rate and tick rate with both engines running.
```

### 3.2 (Sonnet): walkthrough mode

```
Session 3.2. Read docs/PLAN.md section 2.3 and spec section 17. Build Walkthrough mode: ten steps matching the demo beats, each with one or two plain sentences of caption, the camera framing, Next and Back, and a marker that the event was injected for the walkthrough. Every response must be computed live by the real system; no scripted outcomes. The visitor can leave at any step and keep operating. Captions use only spec terms, no marketing language. Keyboard operable. Add a test that runs the whole walkthrough headlessly against the engine and checks each beat's expected state transition (false alarm closed, lease held, FACT switch, VALUE escalation, shield refusal).
```

### 3.3 (Opus): lab backend

```
Session 3.3. Read docs/PLAN.md section 2.4, spec section 5.5, samanvay/core/zones.py and samanvay/sim/scenario_generator.py. An edited scenario must be stored in the run log so that replay can rebuild it. Implement: the AgentTypeSpec and TaskTypeSpec plugin protocols exactly as specified and the inspection_crawler example (about 40 lines) that receives tasks it is capable of with zero planner changes (test this); scenario editing operations (set epicentre, paint rubble, water and no-fly cells, place hidden survivors with urgency marked as ground truth and lab-only, set wind, schedule events) producing a ScenarioManifest validated by the same schema (bump the schema version), with save and load; fleet roster editing with validation (capabilities, traversable classes, endurance, radio range). Plugins load from validated declarative JSON, never from arbitrary code. Add tests, including a Hypothesis test that random valid scenarios generate and run without exceptions.
```

### 3.4 (Sonnet): lab front end, close M3

```
Session 3.4. Build the Lab UI for the backend from 3.3: scenario editor on the map (paint tools as text controls, no icons), survivors shown only in lab mode and clearly labelled as ground truth, wind and event scheduling, fleet builder form with the crawler example, save and load. Compare, Walkthrough and Lab are reached from the single header stage control or a text menu, no sidebar. Run design-reviewer and evidence-auditor, fix must-fix items, then the milestone-report skill for M3 and stop.
```

---

## M4: browser runtime and Vercel

### 4.1 (Opus): Python in the browser

```
Session 4.1. Read docs/PLAN.md section 3 items 2 and 5, and samanvay/server/session.py. The hosted version cannot run FastAPI, so the same Python package runs in a Web Worker with Pyodide.

First verify, against the current stable Pyodide release's package list, that numpy, scipy, pydantic, pydantic_core, cryptography, shapely and pyproj are available at versions compatible with our lock file; ortools is not, so B3 is local-only. Pin one release in an ADR (CDN versus self-hosting only the needed packages; measure each download size).

Replace the WebSocket transport with a transport interface carrying the same message types: WebSocket transport (local) and Worker transport (hosted). The UI must not know which is active. Handle boot with real progress (megabytes loaded), and failure with automatic fallback to Replay mode. Measure forecast time in the worker. The number of futures must depend only on the mode, never on measured speed, because that would break replay (docs/adr/0010). If 64 is too slow, choose a fixed lower N for the browser, store it in the run log and show it in the Foresight panel. Run the deterministic smoke mission in the worker and compare its log digest with the native run (they should match, or the difference must be explained).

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
Session 5.1. Read docs/PLAN.md section 5, spec sections 6.1.6, 7.3 and 10, and docs/adr/0010. First review with me every modelling choice in ADR 0010, because they are frozen after this session. Then implement scenario families F1 to F4 (F2 flood, F3 industrial fire, F4 night and degraded comms), baselines B0, B1 and B2 (reuse the ones from session 3.1) and B3 (OR-Tools prize-collecting routing with a 1 s limit, local only), the E-thr and E-util escalation variants for the USP study, the paired-by-seed runner, the registry (scenario, seed, policy, metric, value, commit), and the evaluation freeze check (registry rejects held-out runs from any commit other than the eval-freeze tag).

The runner covers all five real zones. Tune only on F1 seeds 0 to 49. Seeds 5, 7, 11, 13 and 42 were already used while building. Then write docs/preregistration.md containing every target from the spec (and any you add), commit it, and create the eval-freeze git tag. Stop there: do not run held-out seeds in this session. Test the runner on a handful of seeds and verify paired statistics code against known values (bootstrap interval and Wilcoxon with Holm correction on synthetic data).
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
Session 7.2. Rewrite README.md, starting from the current one (what it is, one-link live demo, a short honest results summary generated from the registry, architecture at a glance, how to run locally and with Docker, how to run tests, repository layout, limitations, licence and data attributions) with no emoji and no marketing language. Finish CONTRIBUTING, CHANGELOG, CITATION.cff. Run a full accessibility pass (contrast in both themes, keyboard-only tour of every surface, labels, focus, reduced motion) and fix issues. Capture screenshots of every surface at 1920 x 1080, 1366 x 768 and phone width into docs/screens/final/ (or list views for me to check by eye if there is no screenshot tool), and the live site's first-load time.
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
