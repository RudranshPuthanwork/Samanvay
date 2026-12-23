"""Was asking the operator right? Looking back at each decision with the truth (Spec 10.5).

Three operators with different values each pick their favourite plan. A question was worth
asking when, on the numbers shown to them, they would not all pick the same one.

Decisions the swarm takes alone are judged with the truth: every plan that was on the table
is played forward again with the real survivors in their real cells. Taking the decision
alone was wrong when the operators then disagree and one of them loses something material.

The forecast model plays the plans, not the full simulator: replaying every decision of
every mission in the simulator would take days. The stand-in shares Foresight's simple
agents, so this measures the rule for asking, not the forecast itself.
"""

from dataclasses import dataclass
from typing import Final

import numpy as np
from numpy.typing import NDArray

from samanvay.core.belief import BeliefState
from samanvay.core.constants import GRID_WIDTH, MATERIAL_ESA_GAIN, TRIAGE_WEIGHTS
from samanvay.core.models import DecisionClassification, Forecast
from samanvay.core.plans import Plan
from samanvay.core.truth import TruthWorld
from samanvay.w4.rollouts import Futures, simulate

# Expected aid each operator would give up to avoid one point of agent-loss risk [POLICY].
PROFILES: Final[dict[str, float]] = {"cautious": 0.05, "balanced": 0.02, "aggressive": 0.005}
HINDSIGHT_ROLLOUTS: Final = 16
Floats = NDArray[np.float64]


@dataclass(frozen=True)
class Review:
    """What hindsight says about one decision."""

    t: float
    value_question: bool
    options: int  # Plans that ended differently
    worth_asking: bool  # On the forecast, the three operators would not all pick the same plan
    disagree: bool  # The same, with the truth known
    regret: float  # Most aid-equivalent any operator loses by the plan that was taken alone


def _favourites(aid: Floats, loss: Floats) -> list[NDArray[np.bool_]]:
    """For each operator, the plans within a material margin of its best."""
    out = []
    for rate in PROFILES.values():
        score = aid - rate * 100.0 * loss
        out.append(score >= score.max() - MATERIAL_ESA_GAIN)
    return out


def _disagree(favourites: list[NDArray[np.bool_]]) -> bool:
    """No plan is among everybody's favourites."""
    return not bool(np.logical_and.reduce(favourites).any())


def review(truth: TruthWorld, belief: BeliefState, plans: list[Plan], forecast: Forecast) -> Review:
    """Play the plans forward with the real survivors and compare what each operator would pick."""
    futures = Futures(belief, list(belief.agents), forecast.crn_seed + 1, HINDSIGHT_ROLLOUTS)
    futures.present[:] = 1.0
    urgencies = list(TRIAGE_WEIGHTS)
    for survivor in truth.survivors.values():
        if not survivor.aided:
            cell = survivor.cell[1] * GRID_WIDTH + survivor.cell[0]
            futures.present[:, cell] = 0.0
            futures.urgency[:, cell] = urgencies.index(survivor.urgency)
    out = simulate(belief, plans, futures)
    aid, loss = out.aid.mean(axis=1), out.lost.mean(axis=1)
    asked = forecast.classification == DecisionClassification.VALUE
    ids = [p.id for p in plans]
    taken = ids.index(forecast.recommended) if forecast.recommended else 0
    distinct = len({(round(float(a), 6), round(float(x), 6)) for a, x in zip(aid, loss)})
    regret = 0.0
    for rate in PROFILES.values():
        score = aid - rate * 100.0 * loss
        regret = max(regret, float(score.max() - score[taken]))
    shown = [c for c in forecast.candidates if c.plan_id in forecast.front]
    picks = {max(shown, key=lambda c: c.esa_mean - rate * 100.0 * c.p_agent_loss).plan_id for rate in PROFILES.values()}
    return Review(
        belief.t, asked, distinct, len(picks) > 1, _disagree(_favourites(aid, loss)), 0.0 if asked else regret
    )
