"""Turns the registry into the numbers people read: the Results view, the report and the README.

Nothing here is typed by hand. Every figure is computed from ``registry.jsonl``, and the
output carries the commit the missions ran on.
"""

import csv
import json
from pathlib import Path
from typing import Any, Final

import numpy as np

from samanvay.core.setup import FAMILIES
from samanvay.eval.experiments import BASELINES, HELD_OUT, STRESSES, checksum
from samanvay.eval.registry import FREEZE_TAG, load
from samanvay.eval.statistics import Paired, compare, holm
from samanvay.run.baselines import PLANNERS

Rows = dict[int, dict[str, float]]
STRESS_NAMES: Final = {
    "drain": "Batteries drain twice as fast",
    "detection": "Sensors find 20 % less",
    "wind": "Wind half as strong again",
    "dropouts": "Links drop twice as often",
}


def _paired(ours: Rows, theirs: Rows, metric: str) -> Paired | None:
    seeds = sorted(s for s in ours.keys() & theirs.keys() if metric in ours[s] and metric in theirs[s])
    if not seeds:
        return None
    return compare([ours[s][metric] for s in seeds], [theirs[s][metric] for s in seeds])


def _shown(planner: str, result: Paired) -> dict[str, Any]:
    return {
        "planner": planner,
        "name": PLANNERS[planner],
        "n": result.n,
        "mean": round(result.mean, 3),
        "low": round(result.low, 3),
        "high": round(result.high, 3),
        "p": result.p,
        "ahead": result.better,
        "behind": result.worse,
    }


def _lost(planner: str, result: Paired, theirs: float) -> dict[str, Any]:
    """Two digits, so that every page that shows a small number rounds it the same way."""
    shown = {"mean": round(result.mean, 2), "low": round(result.low, 2), "high": round(result.high, 2)}
    return {**_shown(planner, result), **shown, "theirs": round(theirs, 2)}


def _mean(rows: Rows, metric: str) -> float:
    values = [r[metric] for r in rows.values() if metric in r]
    return float(np.mean(values)) if values else float("nan")


def _sum(rows: Rows, metric: str) -> float:
    return float(sum(r.get(metric, 0.0) for r in rows.values()))


def _profile(planner: str, rows: Rows) -> dict[str, Any]:
    """How one planner did on one family, per mission."""
    survivors = _sum(rows, "survivors")
    return {
        "planner": planner,
        "name": PLANNERS[planner],
        "missions": len(rows),
        "esa": round(_mean(rows, "esa"), 2),
        "aided_share": round(_sum(rows, "aided") / survivors, 3) if survivors else 0.0,
        "agents_lost": round(_mean(rows, "agents_lost"), 3),
        "duplicates": round(_mean(rows, "duplicates"), 2),
        "rescues_failed": round(_mean(rows, "rescues_failed"), 2),
        "churn": round(_mean(rows, "churn_per_agent_10min"), 2),
        "questions": round(_mean(rows, "questions"), 2),
    }


def _asking(planner: str, rows: Rows) -> dict[str, Any]:
    """How well a rule decides what goes to a person."""
    asked, alone = _sum(rows, "questions"), _sum(rows, "decisions_alone")
    return {
        "planner": planner,
        "name": PLANNERS[planner],
        "missions": len(rows),
        "per_hour": round(_mean(rows, "questions_per_hour"), 2),
        "asked": int(asked),
        "worth": int(_sum(rows, "questions_worth_asking")),
        "precision": round(_sum(rows, "questions_worth_asking") / asked, 3) if asked else None,
        "precision_hindsight": round(_sum(rows, "questions_worth_asking_in_hindsight") / asked, 3) if asked else None,
        "alone": int(alone),
        "alone_wrongly": int(_sum(rows, "decisions_alone_wrongly")),
        "alone_wrongly_share": round(_sum(rows, "decisions_alone_wrongly") / alone, 4) if alone else None,
        "esa": round(_mean(rows, "esa"), 2),
        "agents_lost": round(_mean(rows, "agents_lost"), 3),
    }


def _pool(data: dict[tuple[str, str, str], Rows], planner: str, families: list[str]) -> Rows:
    """All families together. Seeds repeat between families, so they are numbered on."""
    out: Rows = {}
    for i, family in enumerate(families):
        for seed, metrics in data.get(("main", family, planner), {}).items():
            out[seed + 100_000 * i] = metrics
    return out


def _targets(data: dict[tuple[str, str, str], Rows], families: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The preregistered targets, met or not (docs/preregistration.md)."""
    every = list(HELD_OUT)
    ours, b1, b3 = (_pool(data, p, every) for p in ("S", "B1", "B3"))
    random: Rows = {
        seed + 10_000 * i: metrics
        for i, family in enumerate(FAMILIES)
        for seed, metrics in data.get(("random", family, "S"), {}).items()
    }
    asking = _asking("S", ours)
    against_b1 = {f["id"]: next(r for r in f["against"] if r["planner"] == "B1") for f in families if f["against"]}
    lost = _sum(ours, "agents_lost")
    finished = [m for m in random.values() if m.get("finished", 0.0) == 1.0]
    replayed = [m for m in finished if m.get("replayed") == 1.0]
    rows: list[tuple[int, str, str, str, bool | None]] = [
        (
            1,
            "Aid, ahead of the nearest agent, re-planned (B1)",
            "Interval above 0 in every family",
            ", ".join(f"{k} {r['mean']:+.2f} [{r['low']:+.2f}, {r['high']:+.2f}]" for k, r in against_b1.items()),
            all(r["low"] > 0 for r in against_b1.values()) if against_b1 else None,
        ),
        (2, "Aid against B0, B2 and B3", "None set, every result shown", "See the chart", None),
        (
            3,
            "Rescues missed per mission",
            "Not more than the routing optimiser (B3)",
            f"{_mean(ours, 'rescues_failed'):.2f} against {_mean(b3, 'rescues_failed'):.2f}",
            _mean(ours, "rescues_failed") <= _mean(b3, "rescues_failed"),
        ),
        (4, "Agents lost", "0 in all runs", f"{lost:.0f} in {len(ours)} missions", lost == 0),
        (
            5,
            "Tasks done twice per mission",
            "Fewer than B1",
            f"{_mean(ours, 'duplicates'):.2f} against {_mean(b1, 'duplicates'):.2f}",
            _mean(ours, "duplicates") < _mean(b1, "duplicates"),
        ),
        (
            6,
            "Questions worth asking",
            "At least 80 %",
            f"{100 * (asking['precision'] or 0):.0f} % of {asking['asked']}",
            (asking["precision"] or 0) >= 0.8,
        ),
        (
            7,
            "Decisions wrongly taken alone",
            "At most 5 %",
            f"{100 * (asking['alone_wrongly_share'] or 0):.1f} % of {asking['alone']}",
            (asking["alone_wrongly_share"] or 0) <= 0.05,
        ),
        (8, "Questions per mission hour", "At most 6", f"{asking['per_hour']:.1f}", asking["per_hour"] <= 6),
        (
            9,
            "Time from event to new plan, 95th percentile",
            "Under 0.5 s",
            f"{_mean(ours, 'replan_p95_s'):.2f} s, mean over missions",
            _mean(ours, "replan_p95_s") < 0.5,
        ),
        (
            10,
            "Tasks moved, per agent in 10 minutes",
            "Fewer than B1",
            f"{_mean(ours, 'churn_per_agent_10min'):.2f} against {_mean(b1, 'churn_per_agent_10min'):.2f}",
            _mean(ours, "churn_per_agent_10min") < _mean(b1, "churn_per_agent_10min"),
        ),
        (
            11,
            "Randomised missions that finish and replay exactly",
            "All 1,000",
            f"{len(replayed)} of {len(random)}",
            len(replayed) == len(random) if random else None,
        ),
        (
            12,
            "Seconds a drone spends in dense smoke, randomised missions",
            "0",
            f"{_sum(random, 'seconds_in_dense_smoke'):.0f} s in {len(random)} missions",
            _sum(random, "seconds_in_dense_smoke") == 0 if random else None,
        ),
    ]
    return [{"n": n, "measure": m, "target": t, "result": r, "met": met} for n, m, t, r, met in rows]


def summarise(registry: Path) -> dict[str, Any]:
    """Everything the Results view shows."""
    lines = [json.loads(line) for line in registry.read_text(encoding="utf-8").splitlines() if line.strip()]
    data = load(registry)
    families = []
    for family in HELD_OUT:
        ours = data.get(("main", family, "S"), {})
        pairs = {p: _paired(ours, data.get(("main", family, p), {}), "esa") for p in BASELINES}
        against = [_shown(p, r) for p, r in pairs.items() if r is not None]
        for row, corrected in zip(against, holm([row["p"] for row in against])):
            row["p"] = corrected
        planners = [p for p in PLANNERS if ("main", family, p) in data]
        profiles = [_profile(p, data["main", family, p]) for p in planners]
        families.append({"id": family, "name": FAMILIES[family].name, "against": against, "profiles": profiles})

    unseen = [f for f in HELD_OUT if f != "F1"]
    stress = []
    for name in STRESSES:
        key = f"stress-{name}"
        ours = data.get((key, "F1", "S"), {})
        if not ours:
            continue
        found = {p: _paired(ours, data.get((key, "F1", p), {}), "esa") for p in ("B2", "B3")}
        stress.append(
            {
                "id": name,
                "name": STRESS_NAMES[name],
                "esa": round(_mean(ours, "esa"), 2),
                "agents_lost": round(_mean(ours, "agents_lost"), 3),
                "against": [_shown(p, r) for p, r in found.items() if r is not None],
            }
        )
    crawler = data.get(("crawler", "F3", "S"), {})
    pairs = {p: _paired(crawler, data.get(("crawler", "F3", p), {}), "esa") for p in ("B2", "B3")}
    swapped = [_shown(p, r) for p, r in pairs.items() if r is not None]
    compared: list[dict[str, Any]] = [
        *families,
        *stress,
        {"name": "One scout swapped for a crawler", "against": swapped},
    ]
    every = {p: _pool(data, p, list(HELD_OUT)) for p in ("S", *BASELINES)}
    losses = {p: _paired(every["S"], every[p], "agents_lost") for p in BASELINES}
    behind = [{"where": f["name"], **row} for f in compared for row in f["against"] if row["mean"] < 0]
    return {
        "missions": len(lines),
        "errors": sum("error" in line for line in lines),
        "commit": lines[0]["commit"] if lines else "",
        "commits": len({line["commit"] for line in lines}),
        "tag": FREEZE_TAG,
        "checksum": checksum(registry),
        "families": families,
        "targets": _targets(data, families),
        "asking": [
            _asking("S", _pool(data, "S", unseen)),
            *(_asking(p, rows) for p in ("E-thr", "E-util") if (rows := _pool(data, p, unseen))),
        ],
        "stress": stress,
        "crawler": None
        if not crawler
        else {
            "missions": len(crawler),
            "esa": round(_mean(crawler, "esa"), 2),
            "agents_lost": round(_mean(crawler, "agents_lost"), 3),
            "against": swapped,
        },
        "behind": behind,
        # Agents lost, all families together. Not one of the preregistered comparisons.
        "losses": [_lost(p, r, _mean(every[p], "agents_lost")) for p, r in losses.items() if r is not None],
    }


def write_csv(registry: Path, out: Path) -> None:
    """One line per mission, for anyone who wants to check the arithmetic."""
    lines = [json.loads(line) for line in registry.read_text(encoding="utf-8").splitlines() if line.strip()]
    metrics = sorted({name for line in lines for name in line["metrics"]})
    head = ("experiment", "family", "planner", "seed")
    with out.open("w", encoding="utf-8", newline="") as handle:
        table = csv.writer(handle, lineterminator="\n")
        table.writerow([*head, "commit", *metrics])
        for line in lines:
            table.writerow(
                [*(line[h] for h in head), line["commit"][:12], *(line["metrics"].get(m, "") for m in metrics)]
            )
