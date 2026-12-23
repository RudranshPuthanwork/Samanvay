# SAMANVAY

SAMANVAY (समन्वय, coordination) plans and supervises a mixed team of rescue robots after an earthquake, on one laptop with no internet. The robots and the disaster are simulated. The planner, the forecasts and the safety checks are real code that runs live.

It began as an entry for ELEVATE 1.0, problem statement EL-05.

![The console asking the commander to choose between two plans](docs/screens/M0/3-escalation-1920x1080.png)

## The idea

Most planners give one answer. SAMANVAY asks a question first: is this decision a matter of fact, or a matter of values?

1. When something changes, it builds several plans and tries each one in the same 64 simulated futures.
2. If one plan is credibly better or equal on every count, that is a **fact**. The system switches to it and explains why.
3. If one plan helps more people but risks losing a robot, that is a **value** judgement. The system shows the trade and asks the commander. If nobody answers in 30 s, it takes the marked default.

## What happens in a mission

- Two scout drones search. Their cameras miss people and raise false alarms, so every report is checked before a rescue is sent.
- A cargo drone and a ground rover carry medical kits. A relay drone keeps the team in radio contact.
- Smoke spreads with the wind, aftershocks block streets, radio links drop and batteries drain.
- A separate safety shield checks every order, including the commander's.
- Every decision goes into a signed log. The log can be checked for changes, and the mission can be run again from it.

Missions run on real streets in Vile Parle West, Andheri, Bandra, Dharavi and Colaba, or on a practice grid.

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

## Results

No valid evaluation yet. Earlier numbers were removed because they compared the system with stand-ins that shared its bugs. A fair comparison, with targets written down before the runs, is milestone 5.

## Limits

- It is a simulation. No real robot has flown with it.
- Survivors, damage, smoke and the base position are invented. Streets and buildings are what OpenStreetMap volunteers have mapped, and unmapped ground counts as open.
- One earthquake family exists. Flood, fire and night scenarios are planned.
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
| `src` | The console, in React |
| `tests` | Python tests |
| `docs` | Plan, sessions, status, decisions and reports |

Import rules checked by tests keep the planner away from the hidden truth, and keep the safety shield independent of the planner.

## Data

Map data © OpenStreetMap contributors, Open Database License. The city map file was cut from the Protomaps build of the same data.
