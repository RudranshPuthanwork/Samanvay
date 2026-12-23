"""The measuring code itself: statistics, the freeze and the hindsight review."""

import json
from pathlib import Path

import numpy as np
import pytest
from scipy import stats

from samanvay.core.constants import TRIAGE_WEIGHTS
from samanvay.eval import experiments, registry
from samanvay.eval.runs import REAL_ZONES, measure, zone_of
from samanvay.eval.statistics import compare, holm


def test_the_interval_covers_the_true_mean_about_95_percent_of_the_time() -> None:
    rng = np.random.default_rng(3)
    hits = 0
    for i in range(200):
        a = rng.normal(1.0, 2.0, 40)
        result = compare(list(a), [0.0] * 40, seed=i)
        hits += result.low <= 1.0 <= result.high
    assert 180 <= hits <= 198


def test_the_paired_test_matches_scipy_and_counts_wins() -> None:
    a, b = [3.0, 1.0, 4.0, 1.5, 5.0, 9.0], [2.0, 1.0, 4.5, 1.0, 3.0, 2.0]
    result = compare(a, b)
    assert (result.better, result.worse, result.n) == (4, 1, 6)
    assert result.mean == pytest.approx(np.mean(np.subtract(a, b)))
    assert result.p == pytest.approx(stats.wilcoxon(np.subtract(a, b), zero_method="wilcox").pvalue)
    assert compare(a, a).p == 1.0


def test_holm_against_a_worked_example() -> None:
    # Four p-values: 0.01 x 4, 0.02 x 3, 0.03 x 2, 0.04 x 1, never decreasing.
    assert holm([0.01, 0.04, 0.03, 0.02]) == pytest.approx([0.04, 0.06, 0.06, 0.06])
    assert holm([0.5, 0.9]) == pytest.approx([1.0, 1.0])


def test_seeds_go_round_the_real_neighbourhoods() -> None:
    assert [zone_of(s) for s in range(1000, 1005)] == list(REAL_ZONES)


def test_the_preregistered_design_is_paired_and_complete() -> None:
    jobs = list(experiments.main_jobs())
    assert len(jobs) == len({j.key for j in jobs}) == 100 * (5 + 7 * 3)
    by_seed: dict[tuple[str, int], set[str]] = {}
    for job in jobs:
        by_seed.setdefault((job.family, job.seed), set()).add(job.planner)
    assert all({"S", "B0", "B1", "B2", "B3"} <= planners for planners in by_seed.values())
    assert not {job.seed for job in jobs} & set(registry.TUNING_SEEDS)


def test_held_out_seeds_are_refused_without_the_freeze(monkeypatch: pytest.MonkeyPatch) -> None:
    registry.require_freeze([0, 49])
    monkeypatch.setattr(registry, "_git", lambda *args: "")
    with pytest.raises(registry.FreezeError, match="no eval-freeze tag"):
        registry.require_freeze([1000])
    monkeypatch.setattr(registry, "_git", lambda *args: "aaa" if "HEAD" in args else "bbb")
    with pytest.raises(registry.FreezeError, match="only on the commit"):
        registry.require_freeze([1000])


def test_a_mission_measures_the_same_twice() -> None:
    first = measure("S", "F1", 5, duration_s=400.0, hindsight=True)
    again = measure("S", "F1", 5, duration_s=400.0)
    assert {k: v for k, v in first.items() if k in again and k != "replan_p95_s"} == {
        k: v for k, v in again.items() if k != "replan_p95_s"
    }
    assert 0.0 <= first["esa"] <= max(TRIAGE_WEIGHTS.values()) * first["survivors"]
    assert first["decisions_alone_wrongly"] <= first["decisions_alone"]


def test_the_registry_skips_finished_missions_and_records_crashes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "registry.jsonl"
    job = experiments.Job("random", "F1", "S", 3)
    row = experiments._work((job, tmp_path))
    assert row["metrics"]["finished"] == 1.0
    assert row["metrics"]["replayed"] == 1.0
    path.write_text(json.dumps(row) + "\n", encoding="utf-8")
    assert experiments.run([job], path, 1) == 0
    assert registry.load(path)["random", "F1", "S"][3]["finished"] == 1.0

    def crash(*_: object) -> dict[str, float]:
        raise RuntimeError("boom")

    monkeypatch.setattr(experiments, "run_job", crash)
    broken = experiments._work((job, tmp_path))
    assert broken["metrics"] == {"finished": 0.0}
    assert "boom" in broken["error"]
