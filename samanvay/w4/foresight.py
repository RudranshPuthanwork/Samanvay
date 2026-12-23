"""Foresight: compare plans over shared futures and decide who decides (Spec 6.5).

If one plan is better on every count, choosing it is a question of fact and the swarm does
it. If plans trade expected aid against risk to an agent, no amount of computing settles
it, and the question goes to the commander, either through a standing policy or a dialog.
"""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from samanvay.core.belief import BeliefState
from samanvay.core.constants import (
    DOMINANCE_TOLERANCE,
    FORESIGHT_BOOTSTRAP_ROUNDS,
    FORESIGHT_HORIZON_S,
    FORESIGHT_N_ROLLOUTS,
    MATERIAL_ESA_GAIN,
)
from samanvay.core.models import (
    DecisionClassification,
    Forecast,
    ForecastCandidate,
    LossPoint,
    PairedDelta,
    PolicyConfig,
)
from samanvay.core.plans import Plan
from samanvay.w4.rollouts import Futures, simulate

Floats = NDArray[np.float64]
CONFIDENCE_THRESHOLD = 0.5  # Of the comparison rule E-thr
MAX_LOSS_POINTS = 24  # Shown on the map, most frequent first
BALANCED_RATE = 0.02  # Expected aid given up per point of agent-loss risk, for E-util


@dataclass(frozen=True)
class Difference:
    """Plan a minus plan b on each outcome, with 95 % paired bootstrap intervals."""

    aid: float
    aid_ci: tuple[float, float]
    loss: float
    loss_ci: tuple[float, float]
    p1: float
    p1_ci: tuple[float, float]

    def better(self) -> set[str]:
        """Outcomes on which a is credibly and materially better than b."""
        out = set()
        if self.aid_ci[0] > 0.0 and self.aid >= MATERIAL_ESA_GAIN:
            out.add("aid")
        if self.loss_ci[1] < 0.0 and self.loss <= -DOMINANCE_TOLERANCE:
            out.add("loss")
        if self.p1_ci[1] < 0.0 and self.p1 <= -DOMINANCE_TOLERANCE:
            out.add("p1")
        return out

    def no_worse(self) -> bool:
        """No outcome could plausibly be worse by more than the tolerance."""
        eps = DOMINANCE_TOLERANCE
        return self.aid_ci[0] >= -eps and self.loss_ci[1] <= eps and self.p1_ci[1] <= eps

    def dominates(self) -> bool:
        return self.no_worse() and bool(self.better())


class Comparison:
    """Per-rollout outcomes of several plans, compared pairwise."""

    def __init__(self, aid: Floats, lost: Floats, p1_failed: Floats, seed: int):
        self.raw = np.stack([aid, lost, p1_failed])  # outcomes, plans, rollouts
        n = aid.shape[1]
        rows = np.random.default_rng([seed, 99]).integers(0, n, size=(FORESIGHT_BOOTSTRAP_ROUNDS, n))
        self.resampled = self.raw[:, :, rows].mean(axis=3)  # outcomes, plans, rounds

    def interval(self, outcome: int, plan: int) -> tuple[float, float]:
        low, high = np.percentile(self.resampled[outcome, plan], [2.5, 97.5])
        return round(float(low), 4), round(float(high), 4)

    def same(self, a: int, b: int) -> bool:
        return bool(np.allclose(self.raw[:, a], self.raw[:, b]))

    def difference(self, a: int, b: int) -> Difference:
        mean = (self.raw[:, a] - self.raw[:, b]).mean(axis=1)
        bounds = np.percentile(self.resampled[:, a] - self.resampled[:, b], [2.5, 97.5], axis=1)
        ci = [(round(float(bounds[0, i]), 4), round(float(bounds[1, i]), 4)) for i in range(3)]
        m = [round(float(v), 4) for v in mean]
        return Difference(m[0], ci[0], m[1], ci[1], m[2], ci[2])


@dataclass(frozen=True)
class Verdict:
    classification: DecisionClassification
    recommended: int | None
    front: list[int]
    mission_at_risk: bool
    reason: str


def classify(cmp: Comparison, policy: PolicyConfig) -> Verdict:
    """The rule of Spec 6.5.4. Plan 0 is the current plan."""
    k = cmp.raw.shape[1]
    diff = {(a, b): cmp.difference(a, b) for a in range(k) for b in range(k) if a != b}
    aid, loss, p1 = cmp.raw.mean(axis=2)
    at_risk = float(p1.min()) > policy.p1_fail_floor
    front = [i for i in range(k) if not any(diff[j, i].dominates() for j in range(k) if j != i)]
    # A real trade: each plan is credibly better than the other on a different outcome.
    trades = {i for i in front for j in front if i != j and diff[i, j].better() and diff[j, i].better()}
    if trades:
        # The whole front is offered, so a middle way between two extremes is never hidden. Plans that
        # end the same way in every future are one choice, and the least disruptive stands for them.
        choices = [i for n, i in enumerate(front) if not any(cmp.same(i, j) for j in front[:n])]
        allowed = [i for i in choices if policy.max_p_agent_loss is None or loss[i] <= policy.max_p_agent_loss]
        rate = policy.exchange_rate_agent_loss_vs_esa
        if rate is not None and not at_risk:
            pool = allowed or [min(choices, key=lambda i: loss[i])]
            pick = max(pool, key=lambda i: (aid[i] - rate * 100.0 * loss[i], -i))
            return Verdict(DecisionClassification.POLICY, pick, choices, at_risk, "policy_rate")
        reason = "mission_at_risk" if at_risk else "trade_off"
        return Verdict(DecisionClassification.VALUE, None, choices, at_risk, reason)
    better = [i for i in range(1, k) if diff[i, 0].dominates()]
    if better:
        # Of equally good plans, take the one that disturbs the least. They are ordered that way.
        pick = next(i for i in better if not any(diff[j, i].dominates() for j in better if j != i))
        return Verdict(DecisionClassification.FACT, pick, front, at_risk, "dominates_current")
    return Verdict(DecisionClassification.FACT, 0, front, at_risk, "no_credible_gain")


def _distinct(cmp: Comparison) -> list[int]:
    """Plans that differ in at least one future; the least disruptive stands for its twins."""
    plans = range(cmp.raw.shape[1])
    return [i for i in plans if not any(cmp.same(i, j) for j in range(i))]


def classify_by_confidence(cmp: Comparison, policy: PolicyConfig) -> Verdict:
    """Comparison rule E-thr: one confidence, the lowest of three scores, against a threshold."""
    aid, loss, p1 = cmp.raw.mean(axis=2)
    choices = _distinct(cmp)
    share = aid / max(float(aid.max()), 1e-9)
    confidence = np.minimum(np.minimum(share, 1.0 - loss), 1.0 - p1)
    pick = max(choices, key=lambda i: (round(float(confidence[i]), 6), -i))
    at_risk = float(p1.min()) > policy.p1_fail_floor
    if len(choices) > 1 and confidence[pick] < CONFIDENCE_THRESHOLD:
        return Verdict(DecisionClassification.VALUE, None, choices, at_risk, "low_confidence")
    return Verdict(DecisionClassification.FACT, pick, [pick], at_risk, "confident")


def classify_by_utility(cmp: Comparison, policy: PolicyConfig) -> Verdict:
    """Comparison rule E-util: one weighted score; ask when its margin is within the noise."""
    aid, loss, p1 = cmp.raw.mean(axis=2)
    choices = _distinct(cmp)
    at_risk = float(p1.min()) > policy.p1_fail_floor
    score = aid - BALANCED_RATE * 100.0 * loss
    ranked = sorted(choices, key=lambda i: (-round(float(score[i]), 6), i))
    if len(ranked) > 1:
        a, b = ranked[:2]
        spread = (cmp.resampled[0, a] - cmp.resampled[0, b]) - BALANCED_RATE * 100.0 * (
            cmp.resampled[1, a] - cmp.resampled[1, b]
        )
        low, high = np.percentile(spread, [2.5, 97.5])
        if score[a] - score[b] < high - low:
            return Verdict(DecisionClassification.VALUE, None, ranked, at_risk, "small_margin")
    return Verdict(DecisionClassification.FACT, ranked[0], [ranked[0]], at_risk, "clear_margin")


Classifier = Callable[[Comparison, PolicyConfig], Verdict]


def run_foresight(
    belief: BeliefState,
    plans: list[Plan],
    policy: PolicyConfig,
    epoch: int,
    seed: int,
    n_rollouts: int = FORESIGHT_N_ROLLOUTS,
    classifier: Classifier = classify,
) -> Forecast:
    """Forecast every candidate and classify the decision. ``plans[0]`` is the current plan."""
    futures = Futures(belief, list(belief.agents), seed, n_rollouts)
    out = simulate(belief, plans, futures)
    cmp = Comparison(out.aid, out.lost, out.p1_failed, seed)
    verdict = classifier(cmp, policy)
    # First moment at which fewer than half of the futures can still complete every rescue.
    middle = np.sort(out.failure_t, axis=1)[:, n_rollouts // 2]
    candidates = [
        ForecastCandidate(
            plan_id=plan.id,
            esa_mean=round(float(out.aid[i].mean()), 4),
            esa_ci95=cmp.interval(0, i),
            p_agent_loss=round(float(out.lost[i].mean()), 4),
            p_agent_loss_ci95=cmp.interval(1, i),
            p_p1_fail=round(float(out.p1_failed[i].mean()), 4),
            tti_s=round(float(middle[i]), 1) if np.isfinite(middle[i]) else None,
            summary=plan.summary,
            esa_samples=[round(float(v), 3) for v in out.aid[i]],
            routes={aid: s.route for aid, s in plan.schedules.items() if s.route},
            losses=[
                LossPoint(agent_id=aid, cell=cell, share=round(share, 4))
                for aid, cell, share in sorted(out.loss_points[i], key=lambda point: (-point[2], point[0], point[1]))
            ][:MAX_LOSS_POINTS],
            shed_tasks=plan.shed,
        )
        for i, plan in enumerate(plans)
    ]
    deltas = []
    for i in range(1, len(plans)):
        d = cmp.difference(i, 0)
        deltas.append(
            PairedDelta(
                a=plans[i].id,
                b=plans[0].id,
                d_esa_mean=d.aid,
                d_esa_ci95=d.aid_ci,
                d_ploss_ci95=d.loss_ci,
                d_p1fail_ci95=d.p1_ci,
            )
        )
    return Forecast(
        epoch=epoch,
        t=belief.t,
        n_rollouts=n_rollouts,
        horizon_s=FORESIGHT_HORIZON_S,
        crn_seed=seed,
        candidates=candidates,
        paired_deltas=deltas,
        classification=verdict.classification,
        recommended=plans[verdict.recommended].id if verdict.recommended is not None else "",
        front=[plans[i].id for i in verdict.front],
        mission_at_risk=verdict.mission_at_risk,
        p1_fail_by_task={k: round(v, 4) for k, v in out.p1_fail_by_task[verdict.recommended or 0].items()},
        reason=verdict.reason,
    )
