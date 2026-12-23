# SAMANVAY

SAMANVAY (समन्वय, coordination) plans and supervises a mixed team of rescue robots after a disaster, on one laptop with no internet. The robots and the disaster are simulated. The planner, the forecasts and the safety checks are real code that runs live.

It began as an entry for ELEVATE 1.0, problem statement EL-05.

![The console asking the commander to choose between two plans](docs/screens/final/question.png)

## The idea

Most planners give one answer. SAMANVAY asks a question first: is this decision a matter of fact, or a matter of values?

1. When something changes, it builds several plans and tries each one in the same 64 simulated futures.
2. If one plan is credibly better or equal on every count, that is a **fact**. The system switches to it and explains why.
3. If one plan helps more people but risks losing a robot, that is a **value** judgement. The system shows the trade and asks the commander. The map marks where a robot would be lost. If nobody answers in 45 s, it takes the marked default.

## What happens in a mission

- Two scout drones search. Their cameras miss people and raise false alarms, so every report is checked before a rescue is sent.
- A cargo drone and a ground rover carry medical kits. A relay drone keeps the team in radio contact.
- Smoke spreads with the wind, water rises, aftershocks block streets, radio links drop and batteries drain. There are four disasters: an earthquake, a flood, a chemical fire, and an earthquake at night with weak radio.
- A separate safety shield checks every order, including the commander's.
- Every decision goes into a signed log. The log can be checked for changes, and the mission can be run again from it.

Missions run on real streets in Vile Parle West, Andheri, Bandra, Dharavi and Colaba, or on a practice grid.

## What you can open

- **Console**: give an objective, watch the mission, answer questions, inject events, review the signed record.
- **Walkthrough**: the whole story in guided steps. The planner still runs live.
- **Compare**: the same disaster run by SAMANVAY and by a simpler planner, side by side.
- **Scenario lab**: place survivors, rubble and water, change the team, add your own robot type, save it as a file.
- **Results**: the evaluation, including every place where SAMANVAY is behind.
- **Case study** at `/case-study/`: how it works, with eight figures that run the planner's own code.
- **Technical report**: [samanvay-report.pdf](public/samanvay-report.pdf).

| ![Two planners side by side](docs/screens/final/compare.png) | ![The case study](docs/screens/final/case-study.png) |
|---|---|
| ![The first screen, with the disaster to run](docs/screens/final/brief.png) | ![Smoke from an industrial fire, and three plans to choose from](docs/screens/final/fire.png) |

There are two ways to run it. On a laptop, a local Python server drives the console. As a website, the same Python code runs inside the browser and there is no server. Both take the same decisions, hash for hash, in the check that compares them.

## Run it

Needs Python 3.11 and Node.js 20 or later. In Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.lock
npm ci
npm run build
python -m samanvay serve
```

Open `http://127.0.0.1:8000`. For the question in the picture, load Vile Parle West with seed 5, start the mission and wait about two and a half simulated minutes.

| Command | What it does |
|---|---|
| `python -m samanvay serve` | Runs the console |
| `python -m samanvay run --zone bandra --seed 7` | Runs one mission without the console and signs its log |
| `python -m samanvay verify-log runs\<file>.jsonl` | Checks that a log has not been changed |
| `python -m samanvay replay runs\<file>.jsonl` | Runs the mission again and compares every decision |
| `python -m samanvay doctor` | Checks this machine |
| `python -m samanvay evaluate main` | Runs an experiment of the evaluation (many hours) |
| `npm run build:site`, then `npm run site` | Builds the website version and serves it on port 4173 |

Putting it on the web: [docs/deployment.md](docs/deployment.md).

## Results

<!-- results: start -->
4,350 simulated missions, on code frozen at the tag `eval-freeze`. The targets in [docs/preregistration.md](docs/preregistration.md) were written down first. **8 of 11 were met.**

Difference in expected aid per mission, SAMANVAY minus the other planner, with its 95 % interval:

| Disaster | Nearest agent, fixed | Nearest agent, re-planned | Auction, no Foresight | Routing optimiser |
|---|---|---|---|---|
| Urban earthquake | +2.58 [+2.09, +3.07] | +2.36 [+1.85, +2.88] | +0.13 [-0.10, +0.35] | +0.36 [+0.13, +0.59] |
| Flood | +2.56 [+2.17, +2.96] | +2.42 [+1.95, +2.92] | +0.12 [-0.08, +0.32] | +0.26 [+0.02, +0.52] |
| Industrial fire | +1.38 [+1.05, +1.74] | +0.84 [+0.58, +1.10] | +0.22 [+0.07, +0.38] | +0.30 [+0.14, +0.46] |
| Earthquake at night, weak radio | +1.66 [+1.26, +2.06] | +1.23 [+0.84, +1.66] | +0.25 [-0.03, +0.54] | +0.21 [-0.10, +0.53] |

Agents lost per mission, minus the auction without forecasts: -0.10 [-0.16, -0.05]. This comparison was made after the runs and was not a target.

Targets:

| Measure | Target | Result | Met |
|---|---|---|---|
| Aid, ahead of the nearest agent, re-planned (B1) | Interval above 0 in every family | F1 +2.36 [+1.85, +2.88], F2 +2.42 [+1.95, +2.92], F3 +0.84 [+0.58, +1.10], F4 +1.23 [+0.84, +1.66] | yes |
| Rescues missed per mission | Not more than the routing optimiser (B3) | 0.33 against 0.34 | yes |
| Agents lost | 0 in all runs | 61 in 400 missions | **no** |
| Tasks done twice per mission | Fewer than B1 | 0.82 against 2.12 | yes |
| Questions worth asking | At least 80 % | 69 % of 463 | **no** |
| Decisions wrongly taken alone | At most 5 % | 0.4 % of 29259 | yes |
| Questions per mission hour | At most 6 | 2.3 | yes |
| Time from event to new plan, 95th percentile | Under 0.5 s | 0.38 s, mean over missions | yes |
| Tasks moved, per agent in 10 minutes | Fewer than B1 | 0.82 against 4.30 | yes |
| Randomised missions that finish and replay exactly | All 1,000 | 1000 of 1000 | yes |
| Seconds a drone spends in dense smoke, randomised missions | 0 | 144 s in 1000 missions | **no** |
<!-- results: end -->

The seconds in dense smoke are almost all (143 of 144) drones that had already failed on the ground when smoke drifted over them. `scripts/smoke_seconds.py` repeats those six missions. The target stays missed, because that is how it was written down.

The differences to the auction without forecasts and to the routing optimiser are the honest test, because those two get the same knowledge, routes and safety shield. The tables come from the run registry through `scripts/readme_results.py`.

## Limits

- It is a simulation. No real robot has flown with it.
- Survivors, damage, smoke and the base position are invented. Streets and buildings are what OpenStreetMap volunteers have mapped, and unmapped ground counts as open.
- The evaluation has no human in it. How people answer the questions has not been studied.
- One computer at the base makes all the plans. If the base fails, planning stops. That case is not handled.
- Sensor quality, battery drain and smoke danger are stated assumptions, marked in `samanvay/core/constants.py`.
- The log signature shows that a file has not changed since this machine wrote it. It does not show who ran the machine.

## How the code is laid out

| Folder | Role |
|---|---|
| `samanvay/core` | Messages, physics, grid, zones, signing |
| `samanvay/sim` | The simulated world. Only this part knows where survivors are |
| `samanvay/w1` to `w6` | Reading the objective, planning, communication, forecasting, safety, explaining |
| `samanvay/run` | The mission loop, the signed log and replay |
| `samanvay/server` | Local web server |
| `samanvay/eval` | Experiments, statistics and the run registry |
| `src` | The console, and the case study in `src/article` |
| `tests`, `e2e` | Python tests and browser tests |
| `bench`, `paper` | Timing, and the report with its figures |
| `docs` | Plan, status, decision notes and milestone reports |

Import rules checked by tests keep the planner away from the hidden truth, and keep the safety shield independent of the planner.

## Data

Map data © OpenStreetMap contributors, Open Database License. The city map file was cut from the Protomaps build of the same data.

The code is under the [MIT licence](LICENSE). To contribute, read [CONTRIBUTING.md](CONTRIBUTING.md).
