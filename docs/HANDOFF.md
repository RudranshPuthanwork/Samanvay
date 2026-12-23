# Handoff from the M0 build

## What was done

- Sessions 0.2a, 0.2b and 0.3: the mission loop, Foresight, signing, replay and the console were rebuilt. Finding by finding: section 12 of `docs/audit-v3.md`.
- Most of M1: strict typing, lint, import rules, 210 Python and 16 console tests, CI workflow, container files.
- Session 2.1 at 10 m cells: missions run on five real zones, and the 3D map draws the real buildings.
- README, deployment guide, CLAUDE.md, DESIGN.md and SESSIONS.md now describe what exists.

## What is next

Session 0 in `docs/SESSIONS.md`: check all of this on the Windows laptop. Then session 1.

## Decisions made

- `docs/adr/0009-schema-2-2.md` and `docs/adr/0010-model-choices.md`. ADR 0010 lists every departure from the specification.
- Removed from the console because they were invented: drawn-by-loop futures, building details, city damage ranking, judge mode, baseline selector, evidence numbers. `registry.jsonl` was removed for the same reason.
- Removed as dead: copied map libraries in `public/`, old icon assets, unused packages, one-off scripts. All of it is in git history.
- The OpenStreetMap fetcher used to invent a street grid when the download failed. It now stops with an error.
- `.claude/settings.json` now denies `git push`. It asked before.
- `public/mumbai.pmtiles` stays tracked until M4.

## Found, not fixed

- In 3D, belief shading over standing buildings looks close to the rubble colour (session 2A).
- `bin/pmtiles.exe` (57 MB) is still tracked and only needed to rebuild the city map.
- Dharavi and Colaba have large unmapped areas. Some Colaba seeds have a single survivor.
- The forecast takes roughly half a second to a second, so 20x may run slower than its label on a slow machine.
- Escalations can come close together in some seeds (Vile Parle West seed 7 asks four times).

## Needed from you

1. Session 0 in `docs/SESSIONS.md`, including the frame rate on your graphics card.
2. Read `docs/adr/0010-model-choices.md` and say if you disagree with any row.
3. Push the branch yourself when you are happy with it.
4. Docker Desktop, only if you want the container tested.
