"""Run a sample of the evaluated missions again, on the code as it is now.

It answers two questions. Does the present code still give the registered results? And how
were agents lost? The second was not among the preregistered measures, so what it finds is
an explanation after the fact and is reported as one.
"""

import json
import multiprocessing
from collections import Counter
from pathlib import Path
from typing import Any

from samanvay.eval.runs import measure
from samanvay.run.mission import Mission

CLOCK = {"replan_p95_s"}  # Depends on the machine, not on the planner


def _causes(mission: Mission) -> list[str]:
    sim = mission.sim
    return [
        "smoke" if sim._exposure[a.id] >= sim._loss_threshold[a.id] else "battery"
        for a in sim._truth.agents.values()
        if a.lost
    ]


def _again(row: dict[str, Any]) -> dict[str, Any]:
    causes: list[str] = []
    asked = "decisions_alone" in row["metrics"]
    found = measure(
        row["planner"],
        row["family"],
        row["seed"],
        hindsight=asked,
        look=lambda mission: causes.extend(_causes(mission)),
    )
    different = [
        name
        for name, value in row["metrics"].items()
        if name not in CLOCK and abs(found.get(name, float("nan")) - value) > 1e-6
    ]
    return {"planner": row["planner"], "same": not different, "different": different, "causes": causes}


def recheck(registry: Path, every: int, workers: int) -> dict[str, Any]:
    """Repeat every ``every``-th mission of the main experiment, and each one in which SAMANVAY lost an agent."""
    rows = [json.loads(line) for line in registry.read_text(encoding="utf-8").splitlines() if line.strip()]
    main = [r for r in rows if r["experiment"] == "main" and "metrics" in r]
    main.sort(key=lambda r: (r["family"], r["seed"], r["planner"]))
    chosen = [r for i, r in enumerate(main) if i % every == 0 or (r["planner"] == "S" and r["metrics"]["agents_lost"])]
    with multiprocessing.get_context("spawn").Pool(workers) as pool:
        results = pool.map(_again, chosen, chunksize=1)
    ours = [r for r in results if r["planner"] == "S"]
    return {
        "missions": len(results),
        "same": sum(r["same"] for r in results),
        "different": sorted({name for r in results for name in r["different"]}),
        "losses": dict(Counter(cause for r in ours for cause in r["causes"])),
    }
