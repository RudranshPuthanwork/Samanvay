"""The figures of the case study, computed by the same code that flies a mission.

``call`` is what the page uses, through the browser runtime. ``openings`` writes the first
state of every figure to a file, so that the page can be read before Python has loaded.
Everything here is an illustration of one part. None of it feeds a mission.
"""

import json
import math
from collections.abc import Callable
from functools import lru_cache
from typing import Any

import numpy as np
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from numpy.typing import NDArray

from samanvay.core.belief import BeliefState
from samanvay.core.constants import DETECT_THRESHOLD, FORESIGHT_N_ROLLOUTS, LEASE_MARGIN_S
from samanvay.core.crypto import DecisionLogger, compute_decision_hash, public_hex, sign_text, verify_chain, verify_text
from samanvay.core.models import (
    AgentState,
    DecisionRecord,
    Forecast,
    PolicyConfig,
    PriorityClass,
    Task,
    TaskType,
    ValueModel,
)
from samanvay.core.plans import AgentStart, Plan, Schedule
from samanvay.core.registry import LOW_PASS_SENSOR, STANDARD_AGENT_TYPES
from samanvay.core.zones import DEFAULT_ZONE
from samanvay.run.local import OBJECTIVE
from samanvay.run.mission import Mission
from samanvay.w2.auction import Auctioneer
from samanvay.w2.routing import MapView
from samanvay.w3.leases import LeaseManager, silence_limit_s
from samanvay.w4.foresight import Comparison, classify
from samanvay.w4.rollouts import Futures, simulate
from samanvay.w6.templates import plan_name

Floats = NDArray[np.float64]
SEED = 5
MISSION_S = 420  # Long enough for the first question and some of every other decision

# ------------------------------------------------------------------ 1. one mission


@lru_cache(maxsize=1)
def _mission() -> tuple[Mission, BeliefState, list[Plan], Forecast]:
    """A mission, and what the planner knew when it first asked the commander something."""
    mission = Mission("F1", SEED, DEFAULT_ZONE)
    asked: list[tuple[BeliefState, list[Plan], Forecast]] = []

    def watch(belief: BeliefState, plans: list[Plan], forecast: Forecast) -> None:
        if not asked and forecast.classification.value == "VALUE":
            asked.append((_copy(belief), plans, forecast))

    mission.observer = watch
    mission.submit(OBJECTIVE)
    mission.confirm()
    while mission.belief.t < MISSION_S and mission.phase == "running":
        mission.step()
    if not asked:
        raise RuntimeError("the mission never asked the commander anything")
    belief, plans, forecast = asked[0]
    return mission, belief, plans, forecast


def _copy(belief: BeliefState) -> BeliefState:
    """Enough of a copy for a forecast: grids are copied, and agents and tasks never change in place."""
    fields: dict[str, Any] = {k: v.copy() if isinstance(v, np.ndarray | dict) else v for k, v in vars(belief).items()}
    fields["observed_terrain"] = [list(row) for row in belief.observed_terrain]
    return BeliefState(**fields)


def _taken_by(record: DecisionRecord) -> str:
    choice = record.operator_choice
    if choice is not None:
        return "default" if choice.option == "DEFAULT_ON_TIMEOUT" else "commander"
    return "question" if record.classification.value == "VALUE" else "machine"


def decisions() -> dict[str, Any]:
    """Every decision of the mission, with who took it."""
    mission, *_ = _mission()
    rows = [
        {
            "id": r.id,
            "t": round(r.t),
            "kind": r.kind.value,
            "by": _taken_by(r),
            "text": r.explanation,
        }
        for r in mission.log.records
    ]
    return {"seconds": MISSION_S, "seed": SEED, "rows": rows}


# ------------------------------------------------------------------ 2. belief

PATCH = (8, 5)
SURVIVORS = ((2, 1), (6, 3))
ECHO = (4, 2)  # Where the first look reports something that is not there
PRIOR = 0.02


def search(looks: list[list[int]]) -> dict[str, Any]:
    """Look at cells of a small patch in order. Each look is ``[x, y, low]``."""
    belief = BeliefState(grid_size=PATCH, search_prior=np.full((PATCH[1], PATCH[0]), PRIOR))
    draws = np.random.default_rng(SEED)
    high = STANDARD_AGENT_TYPES["scout_drone"].sensor
    assert high is not None
    history: list[dict[str, Any]] = []
    for x, y, low in looks:
        sensor = LOW_PASS_SENSOR if low else high
        rate = sensor.p_detect if (x, y) in SURVIVORS else sensor.p_false_alarm
        first = all((x, y) != (h["x"], h["y"]) for h in history)
        seen = bool(draws.random() < rate) or ((x, y) == ECHO and first)
        before = belief.get_search_prob(x, y)
        after = belief.update_bayesian_cell(x, y, seen, sensor.p_detect, sensor.p_false_alarm)
        history.append({"x": x, "y": y, "low": bool(low), "seen": seen, "before": before, "after": after})
    return {
        "grid": belief.search_prior.tolist(),
        "looks": history,
        "survivors": SURVIVORS,
        "threshold": DETECT_THRESHOLD,
        "high": [high.p_detect, high.p_false_alarm],
        "low": [LOW_PASS_SENSOR.p_detect, LOW_PASS_SENSOR.p_false_alarm],
    }


# ------------------------------------------------------------------ 3. auction

_AUCTION_CELLS = (4, 45)


def _auction(places: list[tuple[int, int]], urgencies: list[str], homes: list[tuple[int, int]], regret: bool) -> Any:
    """Give out rescues one at a time, by largest regret or by the largest gain."""
    belief = BeliefState()
    for i, (place, urgency) in enumerate(zip(places, urgencies, strict=True)):
        name = f"R{i + 1}"
        belief.tasks[name] = Task(
            id=name,
            type=TaskType.DELIVER,
            priority_class=PriorityClass.P1,
            location=place,
            requires=["deliver"],
            value_model=ValueModel(urgency=urgency, p_real=1.0),  # type: ignore[arg-type]
        )
    starts = {
        f"C{i + 1}": AgentStart(f"C{i + 1}", "ground_rover", home, 1.0, len(places), 0.0)
        for i, home in enumerate(homes)
    }
    auctioneer = Auctioneer(belief, starts)
    view = MapView(belief)
    queues: dict[str, list[str]] = {aid: [] for aid in starts}
    schedules: dict[str, Schedule] = {}
    for aid in starts:
        schedule = auctioneer.schedule(aid, [], view)
        assert schedule is not None
        schedules[aid] = schedule
    waiting = dict(belief.tasks)
    rounds: list[dict[str, Any]] = []
    while waiting:
        offers = {
            (aid, tid): offer
            for tid, task in waiting.items()
            for aid in starts
            if (offer := auctioneer._best_insertion(aid, task, queues[aid], schedules[aid], view)) is not None
        }
        rows: list[dict[str, Any]] = []
        for tid in waiting:
            bids = sorted(((o[0], aid) for (aid, t), o in offers.items() if t == tid), key=lambda b: (-b[0], b[1]))
            if not bids:
                continue
            gap = bids[0][0] - bids[1][0] if len(bids) > 1 else math.inf
            rows.append({"task": tid, "bids": {aid: gain for gain, aid in bids}, "best": bids[0][1], "regret": gap})
        if not rows:
            break

        def order(row: dict[str, Any]) -> tuple[float, float]:
            gain = row["bids"][row["best"]]
            return (row["regret"], gain) if regret else (gain, 0.0)

        pick = max(rows, key=order)
        aid, tid = pick["best"], pick["task"]
        _, index, schedules[aid] = offers[aid, tid]
        queues[aid].insert(index, tid)
        del waiting[tid]
        for row in rows:
            row["regret"] = None if math.isinf(row["regret"]) else round(row["regret"], 4)
            row["bids"] = {k: round(v, 4) for k, v in row["bids"].items()}
        rounds.append({"rows": rows, "task": tid, "agent": aid, "queues": {k: list(v) for k, v in queues.items()}})
    done = {tid: round(s.done_t[tid]) for s in schedules.values() for tid in s.done_t}
    return {
        "rounds": rounds,
        "value": sum(s.value for s in schedules.values()),
        "done": done,
        "routes": {aid: s.route for aid, s in schedules.items()},
    }


def _instance(seed: int, tasks: int = 5) -> tuple[list[tuple[int, int]], list[str], list[tuple[int, int]]]:
    draws = np.random.default_rng([SEED, seed])
    low, high = _AUCTION_CELLS
    cells = [(int(x), int(y)) for x, y in draws.integers(low, high, size=(tasks + 2, 2))]
    urgencies = [str(u) for u in draws.choice(["critical", "serious", "stable"], size=tasks)]
    return cells[:tasks], urgencies, cells[tasks:]


def auction(seed: int) -> dict[str, Any]:
    """One random set of rescues, given out both ways."""
    places, urgencies, homes = _instance(seed)
    return {
        "seed": seed,
        "tasks": [
            {"id": f"R{i + 1}", "at": p, "urgency": u} for i, (p, u) in enumerate(zip(places, urgencies, strict=True))
        ],
        "agents": [{"id": f"C{i + 1}", "at": p} for i, p in enumerate(homes)],
        "regret": _auction(places, urgencies, homes, regret=True),
        "greedy": _auction(places, urgencies, homes, regret=False),
    }


def auctions(count: int) -> dict[str, Any]:
    """How often each order wins over many random sets."""
    gains = []
    for seed in range(count):
        places, urgencies, homes = _instance(seed)
        both = [_auction(places, urgencies, homes, regret)["value"] for regret in (True, False)]
        gains.append(both[0] - both[1])
    better = sum(g > 1e-6 for g in gains)
    worse = sum(g < -1e-6 for g in gains)
    return {"count": count, "better": better, "worse": worse, "mean": float(np.mean(gains))}


# ------------------------------------------------------------------ 4. foresight


def futures(n: int, seed: int) -> dict[str, Any]:
    """Two plans over the same futures, and over futures drawn separately for each."""
    _, belief, plans, forecast = _mission()
    keep = [p for p in plans if p.id in forecast.front][:2]
    agents = list(belief.agents)
    shared = simulate(belief, keep, Futures(belief, agents, seed, n))
    apart = simulate(belief, keep[1:], Futures(belief, agents, seed + 100_000, n))
    a, b = shared.aid[1], shared.aid[0]
    rows = np.random.default_rng([seed, 99]).integers(0, n, size=(2, 1000, n))

    def interval(resampled: Floats) -> list[float]:
        return [round(float(v), 4) for v in np.percentile(resampled, [2.5, 97.5])]

    return {
        "t": round(belief.t),
        "n": n,
        "seed": seed,
        "plans": [{"id": p.id, "name": plan_name(p.id)} for p in keep],
        "aid": [b.round(3).tolist(), a.round(3).tolist()],
        "loss": [round(float(v), 4) for v in shared.lost.mean(axis=1)],
        "difference": round(float((a - b).mean()), 4),
        "shared": interval((a - b)[rows[0]].mean(axis=1)),
        "separate_difference": round(float(apart.aid[0].mean() - b.mean()), 4),
        "separate": interval(apart.aid[0][rows[0]].mean(axis=1) - b[rows[1]].mean(axis=1)),
    }


# ------------------------------------------------------------------ 5. fact or value

CURRENT = (1.5, 0.10)  # Expected aid and risk of the plan in use


def _outcomes(aid: float, loss: float, n: int = FORESIGHT_N_ROLLOUTS) -> tuple[Floats, Floats]:
    """Rollouts of an invented plan with exactly this mean aid and, to one in n, this risk."""
    draws = np.random.default_rng(SEED)
    noise = draws.standard_normal(n) * 0.35
    lost = np.argsort(np.argsort(draws.random(n))) < round(loss * n)
    return aid + noise - noise.mean(), lost.astype(np.float64)


def verdict(aid: float, loss: float, rate: float | None) -> str:
    """What the rule says when a second plan with these averages stands beside the current one."""
    aids, losses = zip(_outcomes(*CURRENT), _outcomes(aid, loss), strict=True)
    # The invented plans differ a little from future to future, as real ones do.
    wobble = np.random.default_rng(SEED + 1).standard_normal(FORESIGHT_N_ROLLOUTS) * 0.12
    second = aids[1] + wobble - wobble.mean()
    compared = Comparison(np.stack([aids[0], second]), np.stack(losses), np.zeros((2, FORESIGHT_N_ROLLOUTS)), seed=SEED)
    found = classify(compared, PolicyConfig(exchange_rate_agent_loss_vs_esa=rate))
    if found.recommended is None:
        return "ask"
    return f"{found.classification.value.lower()}_{'switch' if found.recommended == 1 else 'keep'}"


def verdicts(rate: float | None) -> dict[str, Any]:
    """The rule over the whole plane. Rows go up in aid, columns in risk."""
    aids = [round(0.9 + 0.075 * i, 4) for i in range(17)]
    risks = [round(i / 64, 6) for i in range(0, 21)]
    return {
        "rate": rate,
        "current": CURRENT,
        "aids": aids,
        "risks": risks,
        "map": [[verdict(a, r, rate) for r in risks] for a in aids],
    }


# ------------------------------------------------------------------ 6. leases


def lease(work_s: int, silent_at: int, silent_s: int) -> dict[str, Any]:
    """One rover with one rescue. It goes silent, and contact may or may not return in time."""
    rover, task = "rover_1", "R1"
    manager = LeaseManager()
    agent = AgentState(id=rover, type="ground_rover", pos=(0, 0), battery=1.0, connected=True, status="executing")
    back = silent_at + silent_s
    horizon = max(back, 3 * work_s) + 60
    rows: list[dict[str, Any]] = [{"t": 0, "kind": "assigned"}]
    released: float | None = None
    limit = 0.0
    for t in range(horizon + 1):
        silent = silent_at <= t < back
        if t == silent_at and t < work_s:
            rows.append({"t": t, "kind": "silent"})
            until = manager.expiry(task)
            limit = silent_at + silence_limit_s((until or t) - t)
        if released is None and not silent and t < work_s:
            manager.renew(agent, float(t), {task: float(work_s)})
        if t == work_s:
            rows.append({"t": t, "kind": "done_silent" if silent else "done"})
            if not silent:
                manager.release(task)
                break
        if silent and released is None and manager.expired(rover, float(t)):
            manager.release(task)
            released = t
            rows.append({"t": t, "kind": "released"})
        if t == back and silent_at < work_s:
            kind = "reconciled" if t >= work_s else "resumed"
            rows.append({"t": t, "kind": f"{kind}_late" if released is not None else kind})
            if t >= work_s or released is not None:
                break
    fresh = LeaseManager()
    fresh.renew(agent, float(max(0, min(silent_at, work_s) - 1)), {task: float(work_s)})
    return {
        "work_s": work_s,
        "silent_at": silent_at,
        "silent_s": silent_s,
        "expiry": fresh.expiry(task),
        "margin": LEASE_MARGIN_S,
        "limit": round(limit),
        "released": released,
        "rows": rows,
    }


# ------------------------------------------------------------------ 7. flight recorder


@lru_cache(maxsize=1)
def _signed() -> tuple[tuple[DecisionRecord, ...], str, str]:
    """Six decisions of the mission as a log of their own, signed by a key made for this page."""
    mission, *_ = _mission()
    log = DecisionLogger()
    kinds: list[str] = []
    for record in mission.log.records:
        # At most two of a kind, so that the short log shows different decisions.
        if kinds.count(record.kind.value) < 2 and len(kinds) < 6:
            kinds.append(record.kind.value)
            log.append(**record.model_dump(exclude={"id", "prev_hash", "hash"}))
    # Any fixed bytes do. A real mission signs with a key that never leaves the machine.
    key = Ed25519PrivateKey.from_private_bytes(bytes(range(32)))
    return tuple(log.records), sign_text(key, log.last_hash), public_hex(key)


def tamper(edited: int | None, text: str | None, rehash: bool) -> dict[str, Any]:
    """Change the words of one record, and perhaps recompute every hash after it. Then check the log."""
    records, signature, public = _signed()
    changed = [r.model_copy(update={"explanation": text}) if r.id == edited and text else r for r in records]
    if rehash:
        previous = changed[0].prev_hash
        for i, record in enumerate(changed):
            linked = record.model_copy(update={"prev_hash": previous})
            changed[i] = linked.model_copy(update={"hash": compute_decision_hash(linked)})
            previous = changed[i].hash
    holds, detail = verify_chain(changed)
    return {
        "records": [
            {
                "id": r.id,
                "t": round(r.t),
                "text": r.explanation,
                "prev": r.prev_hash,
                "hash": r.hash,
                "recomputed": compute_decision_hash(r),
            }
            for r in changed
        ],
        "chain": [holds, detail],
        "signature": verify_text(public, changed[-1].hash, signature),
        "public_key": public,
    }


# ------------------------------------------------------------------ the page

FIGURES: dict[str, Callable[..., dict[str, Any]]] = {
    "decisions": decisions,
    "search": search,
    "auction": auction,
    "auctions": auctions,
    "futures": futures,
    "verdicts": verdicts,
    "lease": lease,
    "tamper": tamper,
}
EXAMPLE = 161  # The set the page opens with. Picked because the two orders differ most in it


def call(name: str, arguments: str) -> str:
    """One figure, asked for in JSON and answered in JSON."""
    return json.dumps(FIGURES[name](*json.loads(arguments)), allow_nan=False)


def openings() -> dict[str, Any]:
    """The state of every figure when the page opens."""
    return {
        "decisions": decisions(),
        "search": search([]),
        "auction": auction(EXAMPLE),
        "auctions": auctions(200),
        "futures": futures(FORESIGHT_N_ROLLOUTS, 1),
        "verdicts": verdicts(None),
        "lease": lease(150, 60, 200),
        "tamper": tamper(None, None, False),
    }
