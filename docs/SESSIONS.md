# SAMANVAY: what is left for you

Milestones 0 to 7 are built. This file lists only the steps that need your computer, your accounts or your judgement. The tests, a full mission and both builds have already passed on your laptop. The first four steps take about an hour. The Claude Code prompts are there for when something fails. The old session prompts are in git history.

## 1. Run it (15 minutes, by hand)

The finished code is already in `D:\Samanvay`, on the branch `feat/m0-honest-mission`. Your old branch and `main` were not changed. Open PowerShell:

```powershell
cd D:\Samanvay
git status
.\.venv\Scripts\Activate.ps1
pip install -r requirements.lock
npm ci
npm run build
python -m samanvay doctor
python -m samanvay serve
```

The packages are already installed there, so `pip` and `npm` finish quickly. `git status` should name the branch and say the working tree is clean. If it does not, stop and ask. `doctor` should pass 4 of 4. Then open `http://127.0.0.1:8000`.

## 2. Look at it (20 minutes, by hand)

- The tour: first screen, "Take the tour", all ten steps.
- Vile Parle West, seed 5: start it and wait for the question at about 02:29. Mark each plan. The routes and the red crosses on the map should change with it.
- Compare: first screen, open "Orders, policy and rivals", choose a rival, start.
- Move the 3D map around while a mission runs at 5×. The old map ran at 60 frames a second on your laptop. The new one draws more (robots, fire, smoke) and has not been measured there. If it stutters, use prompt A.
- `npm run build:site`, then `npm run site`, then `http://127.0.0.1:4173` and `http://127.0.0.1:4173/case-study/`.

**Prompt A (Sonnet), if something looks wrong or fails on Windows**

```text
Read CLAUDE.md, docs/HANDOFF.md and docs/status.md. I ran SAMANVAY on Windows and found this:
<paste the error, or say what looked wrong and on which screen>
Reproduce it first. Then write a test that fails because of it, fix the cause, and run only the tests that apply.
Do not change anything in samanvay/w1 to w6 or samanvay/core: the evaluation was run on that code.
If the cause is there, stop and tell me. Do not push.
```

## 3. Read what you will be asked about (30 minutes, by hand)

- `docs/adr/0010-model-choices.md`: every place where the build differs from the specification. Say if you disagree with one.
- `docs/preregistration.md` and the results in `README.md`. Some targets were missed, and they are shown as missed. Be ready to say why.
- The case study is the shortest way to understand the method.

**Prompt B (Opus), to prepare for questions**

```text
Read README.md, docs/preregistration.md, docs/adr/, paper/report.typ and samanvay/w4/foresight.py.
Ask me the ten hardest questions a robotics reviewer would ask about SAMANVAY, one at a time.
After each answer, say what was wrong or missing, and show the lines of code or the result that settle it.
Do not change any file.
```

## 4. Publish (15 minutes, by hand)

```powershell
git push -u origin feat/m0-honest-mission
git push origin eval-freeze
```

On GitHub, the Actions tab runs the checks for the first time. If one fails, use prompt C. When all are green, merge into `main`. Then follow "The website, on Vercel" in `docs/deployment.md`.

**Prompt C (Sonnet), if a GitHub check fails**

```text
Read .github/workflows/ci.yml and docs/HANDOFF.md. This job failed on GitHub:
<paste the last 60 lines of the log>
Run the same command here. Fix the cause. Do not skip, loosen or delete a test, and do not push.
```

When the site is live, put its address at the top of `README.md` and in `CITATION.cff`, and tag the release:

```powershell
git tag -a v3.0.0 -m "First public version"
git push origin v3.0.0
```

## Optional

**Docker**, if you install Docker Desktop: `docker compose up --build`, then open `http://127.0.0.1:8000`. If it fails, use prompt A with the output.

**Screen reader**: press Ctrl+Win+Enter to start Narrator. Go through the Brief stage and answer one question using only the keyboard.

**Prompt D (Opus), decentralised planner.** It turns the largest stated limitation into a measured comparison. It is a research task of several sessions.

```text
Read CLAUDE.md, docs/PLAN.md section 7, docs/adr/0007-central-planning.md, samanvay/w2/auction.py,
samanvay/run/baselines.py and docs/preregistration.md. Use plan mode.
Plan a consensus-based bundle algorithm (Choi, Brunet and How, 2009) as one more planner beside B0 to B3,
where agents only exchange bids over radio links that exist at that moment. Include unit tests for consensus,
and a second preregistration file with its targets, committed and tagged before any held-out seed is run.
Use new seeds. Do not change the results or the code of the first evaluation. Stop after the plan.
```

**Prompt E (Opus), ROS 2 adapter.** It needs WSL2, Ubuntu, ROS 2 and PX4 simulation, which is a large download and at least a day of setup.

```text
Read CLAUDE.md, docs/PLAN.md section 7 and samanvay/core/registry.py. Use plan mode.
First list what I must install under WSL2, with sizes and commands, and wait for my yes.
Then plan an adapter that sends one scout's route to PX4 in simulation and feeds its position back.
The planner must not change. Stop after the plan.
```
