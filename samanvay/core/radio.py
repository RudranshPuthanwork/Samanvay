"""Radio links and the multihop mesh back to the base (Spec 6.4.1)."""

import math
from collections import deque

from samanvay.core.constants import BASE_COORDINATES, BASE_RADIO_RANGE_M, CELL_METERS

Position = tuple[float, float]


def distance_m(a: Position, b: Position) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1]) * CELL_METERS


def compute_radio_mesh(
    positions: dict[str, Position],
    ranges_m: dict[str, float],
    base_pos: Position = BASE_COORDINATES,
    base_range_m: float = BASE_RADIO_RANGE_M,
) -> tuple[set[str], list[tuple[str, str]]]:
    """Agents that can reach the base over any number of hops, and every live link.

    Two radios are linked when they are within the shorter of their two ranges.
    """
    nodes = {"base": base_pos, **positions}
    ranges = {"base": base_range_m, **ranges_m}
    names = list(nodes)
    links: dict[str, list[str]] = {name: [] for name in names}
    edges: list[tuple[str, str]] = []
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            if distance_m(nodes[a], nodes[b]) <= min(ranges[a], ranges[b]):
                links[a].append(b)
                links[b].append(a)
                edges.append((a, b))
    reached = {"base"}
    frontier = deque(["base"])
    while frontier:
        for other in links[frontier.popleft()]:
            if other not in reached:
                reached.add(other)
                frontier.append(other)
    return reached - {"base"}, edges
