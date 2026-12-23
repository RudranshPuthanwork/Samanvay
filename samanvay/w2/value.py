"""Expected survival-weighted aid, the one planning currency (Spec 6.3.2).

``V_s(t) = p_real * w_u * exp(-t / tau_u)`` for aid that reaches a survivor of urgency
``u`` at time ``t``. This is a priority model the commander sets, not a medical estimate.
Risk to agents is never part of it. Foresight reports that as a separate outcome.
"""

import math

from samanvay.core.belief import BeliefState
from samanvay.core.constants import (
    DELIVER_DELAY_S,
    TRIAGE_TAU_S,
    TRIAGE_WEIGHTS,
    URGENCY_PRIOR,
    VERIFY_DELIVER_DELAY_S,
)
from samanvay.core.models import Task, TaskType
from samanvay.core.registry import STANDARD_AGENT_TYPES, sensor_for


def compute_survivor_value(urgency: str, p_real: float, completion_time_s: float) -> float:
    """Value of aid that arrives at ``completion_time_s`` after the mission start."""
    return p_real * TRIAGE_WEIGHTS[urgency] * math.exp(-max(0.0, completion_time_s) / TRIAGE_TAU_S[urgency])


def expected_value(p_real: float, completion_time_s: float) -> float:
    """The same, averaged over the urgency prior, for survivors nobody has assessed yet."""
    return sum(
        share * compute_survivor_value(urgency, p_real, completion_time_s) for urgency, share in URGENCY_PRIOR.items()
    )


def search_mass(task: Task, belief: BeliefState) -> float:
    """Expected number of survivors a sweep of this sub-sector would detect."""
    scout = next(t for t, spec in STANDARD_AGENT_TYPES.items() if "aerial_search" in spec.capabilities)
    sensor = sensor_for(scout, task.low_pass)
    assert sensor is not None
    return sensor.p_detect * sum(float(belief.search_prior[y, x]) for x, y in task.cells)


class Valuer:
    """Task values against one snapshot of the belief."""

    def __init__(self, belief: BeliefState) -> None:
        self._belief = belief
        self._mass: dict[str, float] = {}

    def value(self, task: Task, done_t: float) -> float:
        if task.type == TaskType.DELIVER:
            return compute_survivor_value(task.value_model.urgency, task.value_model.p_real, done_t)
        if task.type == TaskType.VERIFY:
            return expected_value(task.value_model.p_real, done_t + DELIVER_DELAY_S)
        if task.type == TaskType.SEARCH:
            if task.id not in self._mass:
                self._mass[task.id] = search_mass(task, self._belief)
            return expected_value(self._mass[task.id], done_t + VERIFY_DELIVER_DELAY_S)
        return 0.0
