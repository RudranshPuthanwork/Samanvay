"""Relay placement (Spec 6.4.4).

Try every third cell the relay can hover over, and count how many (agent, moment) pairs
over the next five minutes would have a path to the base with the relay there.
"""

import numpy as np
from numpy.typing import NDArray

from samanvay.core.constants import BASE_COORDINATES, BASE_RADIO_RANGE_M, CELL_METERS, GRID_HEIGHT, GRID_WIDTH
from samanvay.core.grid import Cell, octile
from samanvay.core.registry import STANDARD_AGENT_TYPES

BoolGrid = NDArray[np.bool_]


def place_relay(
    positions: dict[str, NDArray[np.float64]],
    types: dict[str, str],
    relay_pos: Cell,
    allowed: BoolGrid,
    relay_type: str = "relay_drone",
) -> tuple[Cell, float] | None:
    """Best relay post and the share of agent time it keeps connected.

    ``positions`` maps each other agent to an array of shape (moments, 2). Ties go to the
    post closest to where the relay already is, so it does not wander for nothing.
    """
    if not positions:
        return None
    names = list(positions)
    where = np.stack([positions[n] for n in names]) * CELL_METERS  # agents, moments, xy
    ranges = np.array([STANDARD_AGENT_TYPES[types[n]].radio_range_m for n in names])
    relay_range = STANDARD_AGENT_TYPES[relay_type].radio_range_m
    base = np.array(BASE_COORDINATES, dtype=np.float64) * CELL_METERS

    to_base = np.linalg.norm(where - base, axis=2) <= np.minimum(ranges, BASE_RADIO_RANGE_M)[:, None]
    pair = np.minimum(ranges[:, None], ranges[None, :])[:, :, None]
    linked = np.linalg.norm(where[:, None] - where[None, :], axis=3) <= pair

    best: tuple[float, float, Cell] | None = None
    for y in range(1, GRID_HEIGHT, 3):
        for x in range(1, GRID_WIDTH, 3):
            if not allowed[y, x]:
                continue
            post = np.array([x, y], dtype=np.float64) * CELL_METERS
            relay_up = np.linalg.norm(post - base) <= min(relay_range, BASE_RADIO_RANGE_M)
            to_relay = np.linalg.norm(where - post, axis=2) <= np.minimum(ranges, relay_range)[:, None]
            reached = to_base.copy()
            up = np.full(where.shape[1], bool(relay_up))
            for _ in range(len(names) + 1):
                up = up | (reached & to_relay).any(axis=0)
                reached = reached | (to_relay & up) | (linked & reached[None]).any(axis=1)
            key = (-float(reached.mean()), octile(relay_pos, (x, y)), (x, y))
            if best is None or key < best:
                best = key
    return (best[2], -best[0]) if best else None
