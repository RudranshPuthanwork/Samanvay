---
name: milestone-report
description: Close out a SAMANVAY milestone from docs/PLAN.md with verified evidence. Use at the end of every milestone, before asking the owner to approve the next one.
---

Close the current milestone. Do every step and do not skip a failing one.

1. Run the full checks, each with a timeout, and record pass or fail with the last lines of output:
   - `pytest -q`
   - `mypy samanvay` (strict on the packages the plan names)
   - `ruff check . && ruff format --check .`
   - `npm run typecheck`, `npm run lint`, `npm run check:design`, `npm run build`
   - the 10-minute smoke mission
2. Exercise every feature that this milestone added or changed, in the running app (server or worker started in the background). For each one, note what you did and what happened.
3. Ask the `design-reviewer` subagent to review the UI changes and the `evidence-auditor` subagent to check claims. Fix every must-fix finding, then run step 1 again.
4. Update `docs/status.md` with each item as built and tested, built and untested, partial, or not started. Update `CLAUDE.md` commands if they changed.
5. Save screenshots of every surface that changed to `docs/screens/<milestone>/` at 1920 × 1080 and 1366 × 768 if a screenshot tool is available; otherwise list the exact views the owner should check by eye.
6. Write the report to `docs/milestones/<milestone>.md` and show it in the chat:
   - exit criterion from `docs/PLAN.md` and whether it is met, with evidence
   - checks table (step 1)
   - features exercised (step 2)
   - reviewer findings and what was fixed
   - known issues and anything cut, with the reason
   - "Needed from you" list
7. Commit with a conventional message. Do not push and do not deploy. Stop and wait for the owner's approval.
