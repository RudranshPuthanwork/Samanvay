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
The evaluation is still running. This section is written from its registry when it ends.
<!-- results: end -->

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
