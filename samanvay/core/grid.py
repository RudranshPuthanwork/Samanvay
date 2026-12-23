"""Shortest paths on the 8-connected grid (Spec 6.3.5).

``Router`` is an immutable snapshot of the map for one class of agent. It runs Dijkstra
from a goal once and then answers every path to that goal by table lookup, which is what
keeps the auction cheap. ``find_path`` is a plain A* for one-off queries.
"""

import heapq
import itertools
import math
from collections.abc import Iterable

import numpy as np
from numpy.typing import NDArray
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

from samanvay.core.constants import GRID_HEIGHT, GRID_WIDTH

Cell = tuple[int, int]
FloatGrid = NDArray[np.float64]
BoolGrid = NDArray[np.bool_]

SQRT2 = math.sqrt(2.0)
_STEPS: list[tuple[int, int, float]] = [
    (1, 0, 1.0),
    (0, 1, 1.0),
    (1, 1, SQRT2),
    (1, -1, SQRT2),
]


def in_grid(cell: Cell) -> bool:
    return 0 <= cell[0] < GRID_WIDTH and 0 <= cell[1] < GRID_HEIGHT


def octile(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Length in cells of the shortest unobstructed 8-connected path."""
    dx, dy = abs(a[0] - b[0]), abs(a[1] - b[1])
    return max(dx, dy) + (SQRT2 - 1.0) * min(dx, dy)


def path_length(path: list[Cell]) -> float:
    """Length of a cell path, in cells."""
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in itertools.pairwise(path))


def straight_cells(start: Cell, goal: Cell) -> list[Cell]:
    """Cells on the straight line from start to goal, both included."""
    n = max(abs(goal[0] - start[0]), abs(goal[1] - start[1]))
    if n == 0:
        return [start]
    return [
        (
            round(start[0] + (goal[0] - start[0]) * i / n),
            round(start[1] + (goal[1] - start[1]) * i / n),
        )
        for i in range(n + 1)
    ]


def terrain_mask(terrain: list[list[str]], traversable: Iterable[str]) -> BoolGrid:
    """True where an agent of this class may be."""
    return np.isin(np.array(terrain), list(traversable))


def _build_edges() -> tuple[NDArray[np.int64], NDArray[np.int64], FloatGrid, NDArray[np.int64]]:
    src, dst, length, corner = [], [], [], []
    for y in range(GRID_HEIGHT):
        for x in range(GRID_WIDTH):
            for dx, dy, step in _STEPS:
                nx, ny = x + dx, y + dy
                if in_grid((nx, ny)):
                    src.append(y * GRID_WIDTH + x)
                    dst.append(ny * GRID_WIDTH + nx)
                    length.append(step)
                    corner.append((y * GRID_WIDTH + nx, ny * GRID_WIDTH + x))
    return np.array(src), np.array(dst), np.array(length), np.array(corner)


_SRC, _DST, _LEN, _CORNER = _build_edges()


class Router:
    """Paths for one agent class on one snapshot of the map."""

    def __init__(self, passable: BoolGrid, hazard: FloatGrid | None = None, hazard_weight: float = 0.0) -> None:
        self.passable = passable
        flat = passable.ravel()
        # A diagonal step may not cut the corner of an impassable cell.
        ok = flat[_SRC] & flat[_DST] & flat[_CORNER[:, 0]] & flat[_CORNER[:, 1]]
        weight = _LEN[ok]
        if hazard is not None and hazard_weight > 0.0:
            h = hazard.ravel()
            weight = weight * (1.0 + hazard_weight * 0.5 * (h[_SRC[ok]] + h[_DST[ok]]))
        n = GRID_WIDTH * GRID_HEIGHT
        self._graph = csr_matrix((weight, (_SRC[ok], _DST[ok])), shape=(n, n))
        self._to_goal: dict[Cell, tuple[FloatGrid, NDArray[np.int32]]] = {}
        self._paths: dict[tuple[Cell, Cell], list[Cell]] = {}

    def _tables(self, goal: Cell) -> tuple[FloatGrid, NDArray[np.int32]]:
        if goal not in self._to_goal:
            dist, pred = dijkstra(
                self._graph,
                directed=False,
                indices=goal[1] * GRID_WIDTH + goal[0],
                return_predecessors=True,
            )
            self._to_goal[goal] = (dist, pred)
        return self._to_goal[goal]

    def nearest_passable(self, cell: Cell) -> Cell | None:
        """The cell itself if passable, else the closest passable one."""
        if in_grid(cell) and self.passable[cell[1], cell[0]]:
            return cell
        ys, xs = np.nonzero(self.passable)
        if len(xs) == 0:
            return None
        i = int(np.argmin((xs - cell[0]) ** 2 + (ys - cell[1]) ** 2))
        return int(xs[i]), int(ys[i])

    def path(self, start: Cell, goal: Cell) -> list[Cell]:
        """Cells from start to goal inclusive, or an empty list when there is no way.

        If the start itself is impassable (smoke has drifted over a hovering drone), the
        path first leaves by the nearest passable cell.
        """
        key = (start, goal)
        if key not in self._paths:
            self._paths[key] = self._compute(start, goal)
        return self._paths[key]

    def _compute(self, start: Cell, goal: Cell) -> list[Cell]:
        if not in_grid(goal) or not self.passable[goal[1], goal[0]]:
            return []
        entry = self.nearest_passable(start)
        if entry is None:
            return []
        dist, pred = self._tables(goal)
        node = entry[1] * GRID_WIDTH + entry[0]
        if not np.isfinite(dist[node]):
            return []
        cells = [] if entry == start else straight_cells(start, entry)[:-1]
        target = goal[1] * GRID_WIDTH + goal[0]
        while node != target:
            cells.append((node % GRID_WIDTH, node // GRID_WIDTH))
            node = int(pred[node])
        cells.append(goal)
        return cells


def find_path(start: Cell, goal: Cell, passable: BoolGrid) -> list[Cell]:
    """A* with the octile heuristic. Same rules as ``Router`` with no hazard cost."""
    if not in_grid(goal) or not passable[goal[1], goal[0]]:
        return []
    if start == goal:
        return [start]
    frontier: list[tuple[float, float, Cell]] = [(octile(start, goal), 0.0, start)]
    came_from: dict[Cell, Cell] = {}
    cost = {start: 0.0}
    while frontier:
        _, g, current = heapq.heappop(frontier)
        if current == goal:
            path = [current]
            while path[-1] in came_from:
                path.append(came_from[path[-1]])
            return path[::-1]
        if g > cost[current]:
            continue
        x, y = current
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                nxt = (x + dx, y + dy)
                if nxt == current or not in_grid(nxt) or not passable[nxt[1], nxt[0]]:
                    continue
                if dx and dy and not (passable[y, x + dx] and passable[y + dy, x]):
                    continue
                candidate = g + (SQRT2 if dx and dy else 1.0)
                if candidate < cost.get(nxt, math.inf):
                    cost[nxt] = candidate
                    came_from[nxt] = current
                    heapq.heappush(frontier, (candidate + octile(nxt, goal), candidate, nxt))
    return []
