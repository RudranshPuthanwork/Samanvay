"""Places a mission can run: five real parts of Mumbai and one practice grid.

The real grids come from OpenStreetMap through scripts/build_zone_grids.py. They hold what
was mapped, so ground marked open may have buildings nobody has drawn yet.
"""

from dataclasses import dataclass
from functools import cache
from pathlib import Path

DATA = Path(__file__).parent / "zones_data"
LETTERS = {"b": "building", "r": "road", "w": "water", ".": "open", "B": "base"}


@dataclass(frozen=True)
class Zone:
    """One mission area. ``centre`` is longitude, latitude."""

    id: str
    name: str
    centre: tuple[float, float]
    mapped: bool = True


PRACTICE = "practice"
DEFAULT_ZONE = "vile_parle_west"
ZONES: dict[str, Zone] = {
    zone.id: zone
    for zone in (
        Zone("vile_parle_west", "Vile Parle West", (72.8370, 19.1075)),
        Zone("andheri", "Andheri", (72.8464, 19.1197)),
        Zone("bandra", "Bandra", (72.8295, 19.0596)),
        Zone("dharavi", "Dharavi", (72.8567, 19.0434)),
        Zone("colaba", "Colaba", (72.8147, 18.9067)),
        Zone(PRACTICE, "Practice grid", (72.8370, 19.1075), mapped=False),
    )
}


@cache
def _rows(zone_id: str) -> tuple[str, ...]:
    return tuple((DATA / f"{zone_id}.txt").read_text(encoding="ascii").split())


def mapped_terrain(zone_id: str) -> list[list[str]]:
    """The terrain of a real zone, as a fresh copy."""
    if zone_id not in ZONES or not ZONES[zone_id].mapped:
        raise ValueError(f"There is no mapped zone {zone_id!r}")
    return [[LETTERS[letter] for letter in row] for row in _rows(zone_id)]
