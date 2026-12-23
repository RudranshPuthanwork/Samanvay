"""The case study figures, the recorder and the evidence summary."""

import gzip
import json
from pathlib import Path

import pytest

from samanvay.eval.summary import summarise, write_csv
from samanvay.run import article
from samanvay.run.local import LocalSession, record
from samanvay.w2.auction import Auctioneer


def test_search_figure_moves_belief_the_right_way():
    empty, echo, twice = article.search([]), article.search([[4, 2, 0]]), article.search([[4, 2, 0], [4, 2, 1]])
    assert empty["grid"][2][4] == article.PRIOR
    assert echo["looks"][0]["seen"] and echo["grid"][2][4] > empty["grid"][2][4]
    assert not twice["looks"][1]["seen"] and twice["grid"][2][4] < echo["grid"][2][4]


@pytest.mark.parametrize("seed", range(12))
def test_auction_figure_is_the_auction_of_the_planner(seed, monkeypatch):
    """Stepping through the rounds gives the plan that the planner's own loop gives."""
    built: list[Auctioneer] = []
    original = Auctioneer.__init__

    def keep(self, *args):
        original(self, *args)
        built.append(self)

    monkeypatch.setattr(Auctioneer, "__init__", keep)
    shown = article.auction(seed)["regret"]
    planner = built[0]
    view = article.MapView(planner._belief)
    real = planner.run({}, planner._belief.tasks.values(), dict.fromkeys(planner.starts, view))
    assert real.queues == shown["rounds"][-1]["queues"]
    assert sum(s.value for s in real.schedules.values()) == pytest.approx(shown["value"])


def test_verdict_figure_covers_all_answers():
    assert article.verdict(1.9, 0.0, None) == "fact_switch"
    assert article.verdict(1.2, 0.2, None) == "fact_keep"
    assert article.verdict(2.0, 0.3, None) == "ask"
    assert article.verdict(2.0, 0.2, 0.02) == "policy_switch"
    assert article.verdict(1.6, 0.3, 0.02) == "policy_keep"


@pytest.mark.parametrize(("silent_s", "last"), [(40, "done"), (100, "reconciled"), (200, "reconciled_late")])
def test_lease_figure_tells_the_three_stories(silent_s, last):
    story = article.lease(150, 60, silent_s)
    assert story["rows"][-1]["kind"] == last
    assert (story["released"] is not None) == (last == "reconciled_late")


def test_forger_is_caught_twice():
    article._mission.cache_clear()
    article._signed.cache_clear()
    clean = article.tamper(None, None, False)
    assert clean["chain"][0] and clean["signature"]
    edited = article.tamper(3, "Nothing happened here.", False)
    assert not edited["chain"][0]
    forged = article.tamper(3, "Nothing happened here.", True)
    assert forged["chain"][0] and not forged["signature"]


def test_shared_futures_narrow_the_interval():
    found = json.loads(article.call("futures", "[64, 1]"))
    width = [found[k][1] - found[k][0] for k in ("shared", "separate")]
    assert width[0] < width[1]
    rows = article.decisions()["rows"]
    assert {"machine", "question", "default"} <= {r["by"] for r in rows}


def test_recording_can_be_read_back(tmp_path: Path):
    out = tmp_path / "short.jsonl.gz"
    size = record({"family": "F1", "seed": 5}, out, 20)
    lines = [json.loads(line) for line in gzip.decompress(out.read_bytes()).splitlines()]
    assert size == out.stat().st_size
    assert lines[-1]["report"]["decisions"] and lines[-1]["log"].count("\n") > 3
    with pytest.raises(ValueError):
        record({"family": "F9"}, out, 5)


def test_local_session_refuses_nonsense():
    session = LocalSession(8)
    assert '"ERROR"' in session.receive("{")
    assert session.pace() == 0.0 and session.log() == ""


def _row(planner: str, seed: int, esa: float, **more: float) -> dict:
    metrics = {
        "agents_lost": 0.0, "aided": 3.0, "aided_in_time": 3.0, "churn_per_agent_10min": 1.0, "coverage": 1.0,
        "duplicates": 0.0, "esa": esa, "questions": 1.0, "questions_per_hour": 2.0, "replan_p95_s": 0.1,
        "rescues_failed": 0.0, "rescues_opened": 3.0, "seconds_in_dense_smoke": 0.0, "survivors": 4.0,
        "decisions_alone": 10.0, "decisions_alone_wrongly": 0.0, "questions_worth_asking": 1.0,
        "questions_worth_asking_in_hindsight": 0.0, **more,
    }  # fmt: skip
    return {
        "code": "c", "commit": "a" * 40, "experiment": "main", "family": "F1", "metrics": metrics,
        "planner": planner, "scenario": f"F1_{seed}", "seed": seed, "wall_s": 1.0,
    }  # fmt: skip


def test_summary_counts_wins_and_losses(tmp_path: Path):
    registry = tmp_path / "registry.jsonl"
    rows = [
        _row(p, seed, 5.0 + (seed % 3) * 0.1 + gain, agents_lost=float(p == "S" and seed == 0))
        for seed in range(12)
        for p, gain in (("S", 1.0), ("B0", 0.0), ("B1", 0.5), ("B2", 1.0), ("B3", 1.5))
    ]
    registry.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    found = summarise(registry)
    against = {r["planner"]: r for r in found["families"][0]["against"]}
    assert against["B0"]["mean"] == pytest.approx(1.0) and against["B0"]["ahead"] == 12
    assert against["B3"]["high"] < 0 and against["B3"]["behind"] == 12
    assert [r["planner"] for r in found["behind"]] == ["B3"]
    lost = next(t for t in found["targets"] if t["n"] == 4)
    assert lost["met"] is False
    write_csv(registry, tmp_path / "e.csv")
    assert len((tmp_path / "e.csv").read_text(encoding="utf-8").splitlines()) == 61
