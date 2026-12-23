"""Search tasks: sectors, sub-sectors and sweep paths (Spec 6.3.1, 6.3.4)."""

from typing import Final

from samanvay.core.belief import BeliefState
from samanvay.core.constants import SEARCH_BLOCK
from samanvay.core.grid import Cell
from samanvay.core.models import PriorityClass, Task, TaskType, ValueModel

# Quadrants of the map: min x, max x, min y, max y, both ends included.
SECTOR_BOUNDS: Final[dict[str, tuple[int, int, int, int]]] = {
    "A": (0, 31, 0, 23),  # north-west
    "B": (32, 63, 0, 23),  # north-east
    "C": (0, 31, 24, 47),  # south-west
    "D": (32, 63, 24, 47),  # south-east
}

# Lane offsets inside a block. A high pass sees 5 cells across, a low pass sees 3.
_HIGH_LANES, _HIGH_INSET = (2, 5), 2
_LOW_LANES, _LOW_INSET = (1, 4, 6), 1


def sector_of(cell: Cell) -> str:
    return ("A" if cell[0] < 32 else "B") if cell[1] < 24 else ("C" if cell[0] < 32 else "D")


def sweep_path(x0: int, y0: int, low_pass: bool) -> list[Cell]:
    """Back-and-forth sweep that brings every cell of a block into the sensor footprint."""
    lanes, inset = (_LOW_LANES, _LOW_INSET) if low_pass else (_HIGH_LANES, _HIGH_INSET)
    height = SEARCH_BLOCK[1]
    top, bottom = y0 + inset, y0 + height - 1 - inset
    path: list[Cell] = []
    for i, lane in enumerate(lanes):
        x = x0 + lane
        if path:
            path += [(px, path[-1][1]) for px in range(path[-1][0] + 1, x)]
        ys = range(top, bottom + 1) if i % 2 == 0 else range(bottom, top - 1, -1)
        path += [(x, y) for y in ys]
    return path


def generate_search_tasks(
    sectors: list[str],
    asr_phase: int,
    created_t: float = 0.0,
    round_no: int = 1,
    depends_on: list[str] | None = None,
) -> list[Task]:
    """One SEARCH task per sub-sector of at most 120 cells."""
    low_pass = asr_phase >= 2
    width, height = SEARCH_BLOCK
    tasks = []
    for sector in sectors:
        x_min, x_max, y_min, y_max = SECTOR_BOUNDS[sector]
        number = 0
        for y0 in range(y_min, y_max + 1, height):
            for x0 in range(x_min, x_max + 1, width):
                number += 1
                path = sweep_path(x0, y0, low_pass)
                tasks.append(
                    Task(
                        id=f"search-{sector}{number}-r{round_no}",
                        type=TaskType.SEARCH,
                        priority_class=PriorityClass.P3,
                        asr_phase=min(asr_phase, 2),
                        location=(x0 + width // 2, y0 + height // 2),
                        requires=["aerial_search"],
                        depends_on=depends_on or [],
                        value_model=ValueModel(urgency="stable", p_real=0.0),
                        created_t=created_t,
                        waypoints=path,
                        cells=[(x, y) for y in range(y0, y0 + height) for x in range(x0, x0 + width)],
                        low_pass=low_pass,
                    )
                )
    return tasks


def expected_survivors(belief: BeliefState, sector: str) -> float:
    """Expected number of unfound survivors left in a sector."""
    x_min, x_max, y_min, y_max = SECTOR_BOUNDS[sector]
    return float(belief.search_prior[y_min : y_max + 1, x_min : x_max + 1].sum())
