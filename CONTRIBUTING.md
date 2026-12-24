# Contributing

## Set up

Python 3.11 and Node.js 20 or later. The README has the Windows commands.

## Before a commit

```
ruff check . && ruff format --check .
mypy
lint-imports
pytest -q -n auto
npm run lint
npm test
npm run build
```

`npm run test:e2e` runs the browser tests against the website build (`npm run build:site` first).
They use the browser that `npx playwright install chromium` fetches. To use one that is already installed,
set `CHROMIUM` to its path, for example in PowerShell
`$env:CHROMIUM = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"`.

## Rules that the checks enforce

- Only `samanvay/sim` and `samanvay/eval` may import the truth. The planner sees messages.
- `w1` to `w6` import `core` and never each other. `run` connects them. The shield shares no code with `w2` or `w4`.
- Every number in an explanation comes from the record of the decision.
- The visual rules are in `DESIGN.md`. `node scripts/slop-check.mjs` checks the ones a script can check.

## Rules that need a person

- A change of a message or record means a new schema version and a decision note in `docs/adr`.
- A new parameter carries one of the labels ASSUMPTION, ESTIMATE, POLICY or TARGET.
- The evaluation belongs to the tag `eval-freeze`. A change that makes the planner decide differently makes those results old: write new targets, tag again and run everything again. `python -m samanvay evaluate recheck` tells you whether that has happened.
- Do not claim in a text what the code does not do.

Commit messages follow Conventional Commits, for example `fix(w3): ...`.
