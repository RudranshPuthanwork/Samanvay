"""Wind, smoke, paths and energy."""

import itertools
import math

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from samanvay.core.constants import BASE_COORDINATES, GRID_HEIGHT, GRID_WIDTH
from samanvay.core.energy import reserve_at, travel
from samanvay.core.grid import Router, find_path, path_length
from samanvay.core.plume import advance_plume, forecast_plume, smoke_loss_rate, wind_vector
from samanvay.core.radio import compute_radio_mesh

cells = st.tuples(st.integers(0, GRID_WIDTH - 1), st.integers(0, GRID_HEIGHT - 1))


@pytest.mark.parametrize(
    ("bearing", "east", "south"),
    [(270, 1, 0), (90, -1, 0), (0, 0, 1), (180, 0, -1), (225, math.sqrt(0.5), -math.sqrt(0.5))],
)
def test_wind_blows_away_from_its_bearing(bearing: float, east: float, south: float) -> None:
    assert wind_vector(bearing, 1.0) == pytest.approx((east, south), abs=1e-9)


@pytest.mark.parametrize(("bearing", "axis", "sign"), [(270, 1, 1), (90, 1, -1), (0, 0, 1), (180, 0, -1)])
def test_smoke_drifts_downwind(bearing: float, axis: int, sign: int) -> None:
    source = (32, 24)
    field = np.zeros((GRID_HEIGHT, GRID_WIDTH))
    for _ in range(20):
        field = advance_plume(field, source, bearing, 5.0)
    centre = np.average(np.indices(field.shape)[axis], weights=field)
    assert sign * (centre - (24, 32)[axis]) > 1.0


def test_smoke_moves_when_the_wind_turns() -> None:
    field = forecast_plume(np.zeros((GRID_HEIGHT, GRID_WIDTH)), (32, 22), 225.0, 4.0, 300.0)[-1]
    held = forecast_plume(field, (32, 22), 225.0, 4.0, 200.0)[-1]
    turned = forecast_plume(field, (32, 22), 270.0, 6.5, 200.0)[-1]
    assert np.abs(held - turned).max() > 0.3
    assert turned.min() >= 0.0 and turned.max() <= 1.0


def test_smoke_risk_starts_at_the_onset_and_is_certain_in_dense_smoke() -> None:
    assert smoke_loss_rate(0.19) == 0.0
    assert smoke_loss_rate(0.3) < smoke_loss_rate(0.5) == pytest.approx(0.02)
    assert math.isinf(float(smoke_loss_rate(0.8)))


@settings(max_examples=40, deadline=None)
@given(st.integers(0, 10_000), cells, cells)
def test_router_agrees_with_plain_a_star(seed: int, start: tuple[int, int], goal: tuple[int, int]) -> None:
    passable = np.random.default_rng(seed).random((GRID_HEIGHT, GRID_WIDTH)) > 0.25
    passable[start[1], start[0]] = True
    routed, direct = Router(passable).path(start, goal), find_path(start, goal, passable)
    assert bool(routed) == bool(direct)
    if routed:
        assert routed[0] == start and routed[-1] == goal
        assert path_length(routed) == pytest.approx(path_length(direct))
        for (ax, ay), (bx, by) in itertools.pairwise(routed):
            assert max(abs(ax - bx), abs(ay - by)) == 1
            assert passable[ay, bx] and passable[by, ax], "cut a corner"


@settings(max_examples=60, deadline=None)
@given(
    st.sampled_from(["scout_drone", "cargo_drone", "relay_drone"]),
    cells,
    st.floats(0, 360),
    st.floats(0, 10),
)
def test_the_reserve_always_covers_the_flight_home(
    type_id: str, cell: tuple[int, int], wind_deg: float, wind_mps: float
) -> None:
    open_map = np.ones((GRID_HEIGHT, GRID_WIDTH), dtype=bool)
    home = Router(open_map).path(cell, BASE_COORDINATES)
    _, energy = travel(type_id, home, 0, wind_deg, wind_mps)
    # The reserve uses the straight heading, the path may tack; five points of margin cover it.
    assert reserve_at(type_id, cell, 0, wind_deg, wind_mps) >= energy


def test_a_relay_extends_the_mesh_over_two_hops() -> None:
    ranges = {"scout": 300.0, "relay": 600.0}
    alone, _ = compute_radio_mesh({"scout": (52.0, 2.0)}, {"scout": 300.0})
    bridged, edges = compute_radio_mesh({"scout": (52.0, 2.0), "relay": (32.0, 2.0)}, ranges)
    assert alone == set()
    assert bridged == {"scout", "relay"}
    assert ("base", "scout") not in edges


def test_the_drift_and_the_spread_match_scipy() -> None:
    from scipy.ndimage import convolve, shift

    from samanvay.core.plume import _drift, _neighbours

    field = np.random.default_rng(1).random((GRID_HEIGHT, GRID_WIDTH))
    kernel = np.array([[0.5, 1.0, 0.5], [1.0, 0.0, 1.0], [0.5, 1.0, 0.5]]) / 6.0
    assert np.allclose(_neighbours(field), convolve(field, kernel, mode="constant"))
    for dy, dx in ((0.4, -1.3), (-2.0, 0.0), (0.0, 0.7)):
        assert np.allclose(_drift(field, dy, dx), shift(field, (dy, dx), order=1, mode="grid-constant"))
