"""The search map and the scenario generator."""

import numpy as np
import pytest

from samanvay.core.belief import BeliefState, build_search_prior
from samanvay.core.constants import MAX_SURVIVORS, URGENCY_PRIOR
from samanvay.core.models import EventType
from samanvay.sim.scenario_generator import generate_scenario


def test_one_look_updates_a_cell_by_bayes_rule() -> None:
    belief = BeliefState()
    belief.search_prior[5, 4] = 0.1
    assert belief.update_bayesian_cell(4, 5, False, 0.75, 0.003) == pytest.approx(
        0.1 * 0.25 / (0.1 * 0.25 + 0.9 * 0.997)
    )
    belief.search_prior[5, 4] = 0.1
    assert belief.update_bayesian_cell(4, 5, True, 0.75, 0.003) == pytest.approx(
        0.75 * 0.1 / (0.75 * 0.1 + 0.003 * 0.9)
    )


def test_looks_can_arrive_in_any_order() -> None:
    looks = [(True, 0.75, 0.003), (False, 0.9, 0.001), (False, 0.75, 0.003)]
    results = []
    for order in (looks, looks[::-1]):
        belief = BeliefState()
        belief.search_prior[0, 0] = 0.02
        for look in order:
            posterior = belief.update_bayesian_cell(0, 0, *look)
        results.append(posterior)
    assert results[0] == pytest.approx(results[1])


def test_the_prior_is_highest_where_buildings_met_strong_shaking() -> None:
    _, truth = generate_scenario("F1", 42)
    prior = build_search_prior(truth.base_terrain, truth.epicentre, 28.0)
    assert prior.max() < 0.1 and prior.min() >= 0.0
    kinds = np.array(truth.base_terrain)
    assert prior[kinds == "building"].mean() > 5 * prior[kinds == "open"].mean()
    assert prior[36:, :24].sum() > prior[:12, 40:].sum()


def test_the_prior_is_a_fair_forecast_of_how_many_survivors_there_are() -> None:
    counts = [len(generate_scenario("F1", seed)[1].survivors) for seed in range(60)]
    _, truth = generate_scenario("F1", 0)
    expected = build_search_prior(truth.base_terrain, truth.epicentre, 28.0).sum()
    # The generator caps the count, so it sits a little under the uncapped expectation.
    assert abs(np.mean(counts) - expected) < 2.0
    assert max(counts) <= MAX_SURVIVORS


def test_scenarios_repeat_exactly_by_seed() -> None:
    first, second, other = (generate_scenario("F1", s)[0] for s in (7, 7, 8))
    assert first == second
    assert first.survivors != other.survivors


def test_survivor_urgency_follows_the_stated_shares() -> None:
    urgencies = [s.urgency for seed in range(150) for s in generate_scenario("F1", seed)[0].survivors]
    for urgency, share in URGENCY_PRIOR.items():
        assert urgencies.count(urgency) / len(urgencies) == pytest.approx(share, abs=0.05)


def test_random_events_are_drawn_up_front() -> None:
    _, truth = generate_scenario("F1", 5)
    times = [e.t for e in truth.stochastic_events]
    assert times == sorted(times)
    assert {e.type for e in truth.stochastic_events} <= {
        EventType.AFTERSHOCK,
        EventType.COMMS_LOSS,
        EventType.AGENT_FAILURE,
    }


@pytest.mark.parametrize("family", ["F2", "F3", "F4"])
def test_unbuilt_families_are_refused(family: str) -> None:
    with pytest.raises(ValueError, match="not built yet"):
        generate_scenario(family, 1)
