"""Foresight: shared futures, honest intervals, and who gets to decide."""

import numpy as np
import pytest

from samanvay.core.belief import BeliefState
from samanvay.core.models import DecisionClassification, PolicyConfig, PriorityClass, Task, TaskType, ValueModel
from samanvay.core.plans import AgentStart, Plan
from samanvay.core.plume import forecast_plume
from samanvay.sim.simulator import Simulator
from samanvay.w2.candidates import PlanBuilder
from samanvay.w2.search import generate_search_tasks
from samanvay.w4.foresight import Comparison, classify, run_foresight
from samanvay.w4.rollouts import Futures, _spread, simulate

FACT, VALUE, POLICY = DecisionClassification.FACT, DecisionClassification.VALUE, DecisionClassification.POLICY


def _setting(smoke: bool = False) -> tuple[BeliefState, PlanBuilder]:
    belief = Simulator.create("F1", 42).initial_belief()
    if smoke:
        belief.known_plume = forecast_plume(belief.known_plume, (32, 22), 225.0, 4.0, 400.0)[-1]
    belief.tasks["rescue"] = Task(
        id="rescue",
        type=TaskType.DELIVER,
        priority_class=PriorityClass.P1,
        location=(45, 12),
        requires=["deliver"],
        value_model=ValueModel(urgency="critical", p_real=0.95),
    )
    for task in generate_search_tasks(["A"], 1):
        belief.tasks[task.id] = task
    starts = {
        a.id: AgentStart(a.id, a.type, a.pos, a.battery, a.payload.kits, 0.0)
        for a in belief.agents.values()
        if a.id != "relay-1"
    }
    return belief, PlanBuilder(belief, starts)


def test_identical_plans_are_exactly_equal() -> None:
    belief, builder = _setting()
    plan = builder.repair({}, {}, set())
    twin = Plan("twin", "", plan.queues, plan.schedules, plan.modes)
    forecast = run_foresight(belief, [plan, twin], PolicyConfig(), 1, seed=9)
    assert forecast.candidates[0].esa_samples == forecast.candidates[1].esa_samples
    (delta,) = forecast.paired_deltas
    assert delta.d_esa_mean == 0.0 and delta.d_esa_ci95 == (0.0, 0.0) and delta.d_ploss_ci95 == (0.0, 0.0)
    assert forecast.reason == "no_credible_gain"


def test_shared_futures_make_the_comparison_sharper() -> None:
    belief, builder = _setting()
    good = builder.repair({}, {}, set())
    late = builder.resolve("late", "", {}, {}, set(), drop={"rescue"})
    a = simulate(belief, [good, late], Futures(belief, list(belief.agents), 1)).aid
    b = simulate(belief, [good, late], Futures(belief, list(belief.agents), 2)).aid
    assert np.var(a[0] - a[1]) < 0.5 * np.var(a[0] - b[1])


def test_a_forecast_repeats_for_its_seed_and_changes_with_it() -> None:
    belief, builder = _setting()
    plans = builder.candidates({}, {}, set())
    one, two, other = (run_foresight(belief, plans, PolicyConfig(), 1, seed=s) for s in (5, 5, 6))
    assert one == two
    assert one.candidates[1].esa_samples != other.candidates[1].esa_samples


def test_handing_out_a_waiting_rescue_is_a_question_of_fact() -> None:
    belief, builder = _setting()
    forecast = run_foresight(belief, builder.candidates({}, {}, set()), PolicyConfig(), 1, seed=5)
    assert forecast.classification == FACT
    assert forecast.recommended != "P-current"
    current, best = (
        next(c for c in forecast.candidates if c.plan_id == p) for p in ("P-current", forecast.recommended)
    )
    assert current.p_p1_fail == 1.0 and best.p_p1_fail < 0.1


def test_flying_through_smoke_costs_agent_risk() -> None:
    belief, _ = _setting(smoke=True)
    # Smoke here is risky to fly in but below the level the shield forbids. Only the drone is free.
    cell = (38, 16)
    assert 0.3 < belief.known_plume[cell[1], cell[0]] < 0.5
    belief.tasks["rescue"] = belief.tasks["rescue"].model_copy(update={"location": cell})
    builder = PlanBuilder(belief, {"cargo-1": _setting()[1].starts["cargo-1"]})
    clear, direct = (builder.recipe(name, {}, {}, set()) for name in ("P-clear", "P-direct"))
    assert "rescue" in direct.queues["cargo-1"] and "rescue" not in clear.queues["cargo-1"]
    outcome = simulate(belief, [clear, direct], Futures(belief, list(belief.agents), 3))
    assert outcome.lost[0].mean() < outcome.lost[1].mean()


def test_rollout_smoke_matches_the_shared_physics() -> None:
    belief, _ = _setting(smoke=True)
    batch = _spread(belief, np.ones(3), np.zeros((30, 3)))
    single = forecast_plume(belief.known_plume, belief.plume_source, belief.wind_deg, belief.wind_mps, 300.0)
    assert np.abs(batch[-1, 1] - single[-1]).max() < 1e-3  # Smoke matters from 0.2


# ------------------------------------------------------------------ the decision rule


def _compare(*plans: tuple[float, float, float]) -> Comparison:
    """Plans given as mean aid, loss probability and rescue-failure probability."""
    rng = np.random.default_rng(0)
    noise, luck, luck2 = rng.normal(0, 0.3, 64), np.linspace(0, 1, 64, endpoint=False), rng.permutation(64) / 64
    return Comparison(
        np.stack([aid + noise for aid, _, _ in plans]),
        np.stack([(luck < loss).astype(float) for _, loss, _ in plans]),
        np.stack([(luck2 < p1).astype(float) for _, _, p1 in plans]),
        seed=1,
    )


def test_plans_that_always_end_alike_are_offered_once() -> None:
    verdict = classify(_compare((2.0, 0.0, 0.0), (3.0, 0.2, 0.0), (3.0, 0.2, 0.0)), PolicyConfig())
    assert (verdict.classification, verdict.front) == (VALUE, [0, 1])


def test_better_on_every_count_is_fact() -> None:
    verdict = classify(_compare((2.0, 0.2, 0.2), (3.0, 0.0, 0.0)), PolicyConfig())
    assert (verdict.classification, verdict.recommended) == (FACT, 1)


def test_no_credible_difference_keeps_the_plan() -> None:
    verdict = classify(_compare((2.0, 0.0, 0.0), (2.01, 0.0, 0.0)), PolicyConfig())
    assert (verdict.classification, verdict.recommended, verdict.reason) == (FACT, 0, "no_credible_gain")


def test_aid_against_risk_goes_to_the_operator() -> None:
    verdict = classify(_compare((2.0, 0.0, 0.0), (3.0, 0.2, 0.0)), PolicyConfig())
    assert (verdict.classification, verdict.recommended, verdict.front) == (VALUE, None, [0, 1])


@pytest.mark.parametrize(("rate", "expected"), [(0.005, 1), (0.2, 0)])
def test_a_standing_policy_answers_for_the_commander(rate: float, expected: int) -> None:
    policy = PolicyConfig(exchange_rate_agent_loss_vs_esa=rate)
    verdict = classify(_compare((2.0, 0.0, 0.0), (3.0, 0.2, 0.0)), policy)
    assert (verdict.classification, verdict.recommended) == (POLICY, expected)


def test_a_failing_mission_is_always_escalated_even_under_a_policy() -> None:
    policy = PolicyConfig(exchange_rate_agent_loss_vs_esa=0.02)
    verdict = classify(_compare((2.0, 0.0, 0.6), (3.0, 0.2, 0.5)), policy)
    assert verdict.classification == VALUE and verdict.mission_at_risk


def test_a_dominated_plan_is_never_offered() -> None:
    verdict = classify(_compare((2.0, 0.0, 0.0), (3.0, 0.2, 0.0), (1.0, 0.4, 0.1)), PolicyConfig())
    assert 2 not in verdict.front


def test_loss_points_say_where_the_risk_is():
    """Every future with a lost agent shows up at a cell of that agent's planned route."""
    from samanvay.run.article import _mission

    _, belief, plans, forecast = _mission()
    again = run_foresight(belief, plans, PolicyConfig(), 1, forecast.crn_seed)
    for plan, candidate in zip(plans, again.candidates):
        assert (candidate.p_agent_loss > 0) == bool(candidate.losses)
        assert sum(point.share for point in candidate.losses) >= candidate.p_agent_loss - 1e-3
        for point in candidate.losses:
            route = plan.schedules[point.agent_id].route
            assert min(max(abs(x - point.cell[0]), abs(y - point.cell[1])) for x, y in route) <= 1
