# Handoff from session 0.1

## What was done

- **Housekeeping.** Rules from `.agents/rules/` folded into `DESIGN.md` and `CLAUDE.md`, and `.agents/` deleted. `slop-check.mjs` takes file paths and keeps full-repo mode. The gate now catches every tracking utility and `letter-spacing` outside 0 to 0.01em, including the inline-style form. `.gitignore` covers logs, `*.pmtiles` and recorded runs.
- **Small fixes.** `tracking-tight` removed from the header (the new rule flagged it). The edit hook ignored files on another drive incorrectly, now fixed. `CLAUDE.md` commands corrected.
- **Audit.** `docs/audit-v3.md` written, with screenshots in `docs/screens/audit-v3/`. `docs/status.md` rewritten. `docs/functional-audit.md` marked superseded.

## What is next

The owner reviews section 11 of `docs/audit-v3.md` and decides the re-plan. It recommends splitting 0.2 into 0.2a (world loop) and 0.2b (real Foresight), then 0.3.

## Decisions made

- Session ran in auto mode, not plan mode, so no plan approval step happened. The session prompt was treated as the plan.
- Work is on branch `chore/session-0.1-audit`, not `main`. Not pushed.
- `evaluate` ran from a temporary directory, so `registry.jsonl` is unchanged.
- Nothing large was fixed, as instructed.

## Found, not fixed

- All of `docs/audit-v3.md`.
- `public/mumbai.pmtiles` is now ignored but **still tracked**, so the ignore rule has no effect on it yet. Untracking it breaks fresh clones, Docker and one test until hosting exists.
- `bin/pmtiles.exe` (57 MB) is tracked.
- Probe scripts are in `logs/audit-probes/` (git-ignored). Session 0.2 can turn them into failing tests. The most useful are `probe1.py` (30-minute mission) and `ws.py` (live server).

## Needed from you

1. Decide the session split in section 11 of `docs/audit-v3.md`, and paste that section into the re-planning chat as `docs/SESSIONS.md` asks.
2. Decide on the evidence view: the audit recommends replacing it with `No valid evaluation yet` until M5.
3. Decide on `public/mumbai.pmtiles`: keep it tracked until M4 hosting (recommended), or untrack it now.
4. Read the fps figure in Operate on your laptop. In PowerShell, from `D:\Samanvay`:

   ```powershell
   .\.venv\Scripts\Activate.ps1
   python -m samanvay.cli serve --host 127.0.0.1 --port 8000
   ```

   Open `http://127.0.0.1:8000`, launch a mission, and note the fps readout at the top right of the map. Press Ctrl+C in PowerShell when finished.
5. Install Docker Desktop before session 1.1 if you want the Dockerfile tested on this machine.
