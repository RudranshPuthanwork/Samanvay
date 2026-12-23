"""Time the parts of the planner that decide how fast it can answer.

    python bench/run.py [--out bench/results.json]

Each number is the median of many repeats on the machine named in the output. The largest
is kept as well, because a commander waits for the slow case and not for the median.
"""

import argparse
import json
import os
import platform
import statistics
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np

from samanvay.core.belief import BeliefState
from samanvay.core.constants import FORESIGHT_N_ROLLOUTS
from samanvay.core.models import PolicyConfig, PriorityClass, Task, TaskType, ValueModel
from samanvay.core.plans import AgentStart, Plan
from samanvay.core.zones import DEFAULT_ZONE
from samanvay.run.local import OBJECTIVE
from samanvay.run.mission import Mission
from samanvay.w2.auction import Auctioneer
from samanvay.w2.routing import MapView
from samanvay.w3.relay import place_relay
from samanvay.w4.foresight import run_foresight

NOT_PLANNER = {"article", "baselines", "routing_optimiser", "truth", "local", "engine", "view"}


def timed(work: Callable[[], object], repeats: int) -> dict[str, float]:
    work()  # The first call fills caches and is not counted
    seen = []
    for _ in range(repeats):
        start = time.perf_counter()
        work()
        seen.append(1000 * (time.perf_counter() - start))
    return {"median_ms": round(statistics.median(seen), 2), "max_ms": round(max(seen), 2), "repeats": repeats}


def cpu() -> str:
    try:
        lines = Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines()
        return next(line.split(":", 1)[1].strip() for line in lines if line.startswith("model name"))
    except (OSError, StopIteration):
        return platform.processor() or platform.machine()


def snapshot() -> tuple[BeliefState, list[Plan]]:
    """The first forecast of a real mission with more than two plans to compare."""
    found: list[tuple[BeliefState, list[Plan]]] = []
    mission = Mission("F1", 5, DEFAULT_ZONE)
    mission.observer = lambda belief, plans, _: found.append((belief, plans)) if len(plans) >= 3 else None
    mission.submit(OBJECTIVE)
    mission.confirm()
    while not found:
        mission.step()
    return found[0]


def auction(belief: BeliefState, n_tasks: int, n_agents: int) -> Callable[[], object]:
    draws = np.random.default_rng([7, n_tasks, n_agents])
    view = MapView(belief)
    free = np.argwhere(view.router("cargo_drone").passable)
    places = [(int(x), int(y)) for y, x in draws.choice(free, size=n_tasks + n_agents)]
    crowd = BeliefState(observed_terrain=belief.observed_terrain)
    for i, place in enumerate(places[:n_tasks]):
        crowd.tasks[f"R{i}"] = Task(
            id=f"R{i}",
            type=TaskType.VERIFY,
            priority_class=PriorityClass.P2,
            location=place,
            requires=["verify"],
            value_model=ValueModel(p_real=0.6),
        )
    starts = {f"S{i}": AgentStart(f"S{i}", "scout_drone", p, 1.0, 0, 0.0) for i, p in enumerate(places[n_tasks:])}
    views = {aid: view for aid in starts}
    return lambda: Auctioneer(crowd, starts).run({}, crowd.tasks.values(), views)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path(__file__).with_name("results.json"))
    parser.add_argument("--note", default="", help="anything a reader should know about the machine")
    args = parser.parse_args()

    belief, plans = snapshot()
    rows: list[dict[str, Any]] = []

    def add(part: str, size: str, work: Callable[[], object], repeats: int = 30) -> None:
        row = {"part": part, "size": size, **timed(work, repeats)}
        rows.append(row)
        print(f"{part:<12} {size:<34} {row['median_ms']:>9.2f} ms  (largest {row['max_ms']:.2f} ms)")

    def route() -> object:
        return MapView(belief).router("ground_rover").path((2, 2), (60, 44))

    add("Route", "map graph and one path, 64 by 48 cells", route)
    for tasks, agents in ((5, 2), (10, 4), (20, 4), (20, 8), (40, 8)):
        add("Auction", f"{tasks} tasks, {agents} agents", auction(belief, tasks, agents), 10)
    for n in (16, 64, 256):
        add(
            "Foresight",
            f"{len(plans)} plans, {n} futures",
            lambda n=n: run_foresight(belief, plans, PolicyConfig(), 1, 1, n),  # type: ignore[misc]
            20 if n <= FORESIGHT_N_ROLLOUTS else 8,
        )
    others = {aid: a for aid, a in belief.agents.items() if a.type != "relay_drone"}
    draws = np.random.default_rng(7)
    paths = {aid: np.asarray(a.pos) + draws.uniform(-3, 3, (11, 2)).cumsum(axis=0) for aid, a in others.items()}
    types = {aid: a.type for aid, a in others.items()}
    allowed = MapView(belief).router("relay_drone").passable
    add("Relay", f"best post for {len(others)} agents", lambda: place_relay(paths, types, (10, 10), allowed))

    mission = Mission("F1", 6, DEFAULT_ZONE)
    mission.submit(OBJECTIVE)
    mission.confirm()
    steps = []
    while mission.belief.t < 600 and mission.phase == "running":
        start = time.perf_counter()
        mission.step()
        steps.append(1000 * (time.perf_counter() - start))
    rows.append(
        {
            "part": "Mission",
            "size": "one simulated second, planning included",
            "median_ms": round(statistics.median(steps), 2),
            "p95_ms": round(float(np.percentile(steps, 95)), 2),
            "max_ms": round(max(steps), 2),
            "repeats": len(steps),
        }
    )
    print(f"Mission      {len(steps)} seconds simulated in {sum(steps) / 1000:.1f} s")
    machine = {
        "cpu": cpu(),
        "cores": os.cpu_count(),
        "system": platform.system(),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "note": args.note,
    }
    package = Path(__file__).resolve().parents[1] / "samanvay"
    parts = ("core", "w1", "w2", "w3", "w4", "w5", "w6", "run")
    # The comparison planners and the case study are not part of the planner.
    files = [f for p in parts for f in (package / p).glob("*.py") if f.stem not in NOT_PLANNER]
    lines = {"planner": sum(len(f.read_text(encoding="utf-8").splitlines()) for f in files)}
    args.out.write_text(
        json.dumps({"machine": machine, "lines": lines, "rows": rows}, indent=1) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
