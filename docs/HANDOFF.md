# Handoff

24 December 2026. Milestones 0 to 7 are built on `feat/m0-honest-mission`. What is left needs the owner and is in `docs/SESSIONS.md`.

## Rules for the next change

- The evaluation was run on the code at the tag `eval-freeze`. A change to `samanvay/core`, `sim`, `run` or `w1` to `w6` that changes a decision makes the published results describe older code. `python -m samanvay evaluate recheck` runs a sample of missions again on the current code and says whether they still match.
- Numbers in the README, the results view, the case study and the report come from `public/evidence.json`. Rebuild them, do not type them:

```powershell
python -m samanvay evaluate summary --registry results/registry.jsonl --out public
python scripts/readme_results.py
python paper/build.py
```

- After a change to the message format or to the planner, record the missions of the website again: `python scripts/record_missions.py`, and the figures of the case study: `python -m samanvay article`.

## Decisions made

`docs/adr/` has one note for each. Read 0010 first: it lists every departure from the specification.

The interface was redesigned on 24 December. `DESIGN.md` has the new rules, and `scripts/slop-check.mjs` checks them. The planner did not change: the recheck gives the registered results.

## Found, not fixed

- The rule has a silent band: a plan with clearly more aid, whose extra risk is not proven, is neither adopted nor asked about. The case study and the report say so. Fixing it means a new evaluation.
- Agents are still lost, mostly in smoke. The numbers are in the results.
- Smoke can drift over a drone that has already failed. That is 143 of the 144 seconds in dense smoke, and target 12 stays missed because of how it was written (`scripts/smoke_seconds.py`).
- Dharavi and Colaba have large unmapped areas. Some Colaba seeds have a single survivor.
- Escalations can come close together in some seeds (Vile Parle West seed 7).
- If the base fails, planning stops.
- `npm audit` still names Vite, Vitest and packages they pull in. They are used to build and test, not shipped: `npm audit --omit=dev` finds nothing. The fixes need new major versions of both.
