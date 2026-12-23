"""The real zones: every map loads, the base works, and a rover can get around."""

import json
from pathlib import Path

import numpy as np
import pytest
from scipy.ndimage import label
from shapely.geometry import Point, Polygon

from samanvay.core.constants import BASE_COORDINATES, BASE_STAGING_PADS, GRID_HEIGHT, GRID_WIDTH
from samanvay.core.grid import terrain_mask
from samanvay.core.registry import STANDARD_AGENT_TYPES
from samanvay.core.zones import PRACTICE, ZONES, mapped_terrain
from samanvay.run.mission import Mission
from samanvay.sim.scenario_generator import generate_scenario

MAPPED = [z.id for z in ZONES.values() if z.mapped]


@pytest.mark.parametrize("zone", MAPPED)
def test_a_zone_is_a_full_grid_with_one_clear_base(zone: str) -> None:
    terrain = mapped_terrain(zone)
    assert len(terrain) == GRID_HEIGHT and {len(row) for row in terrain} == {GRID_WIDTH}
    kinds = np.array(terrain)
    assert (kinds == "base").sum() == 1 and terrain[BASE_COORDINATES[1]][BASE_COORDINATES[0]] == "base"
    assert all(terrain[int(y)][int(x)] == "open" for x, y in BASE_STAGING_PADS.values())


@pytest.mark.parametrize("zone", MAPPED)
def test_a_rover_reaches_nearly_all_the_ground(zone: str) -> None:
    ground = terrain_mask(mapped_terrain(zone), STANDARD_AGENT_TYPES["ground_rover"].traversable)
    regions, _ = label(ground)
    x, y = BASE_COORDINATES
    assert (regions == regions[y, x]).sum() / ground.sum() > 0.98


@pytest.mark.parametrize("zone", MAPPED)
def test_building_cells_lie_on_mapped_buildings(zone: str) -> None:
    data = json.loads(Path(f"public/zones/{zone}.json").read_text(encoding="utf-8"))
    shapes = [Polygon(b["coords"]).buffer(0) for b in data["buildings"] if len(b["coords"]) > 3]
    ys, xs = np.nonzero(np.array(mapped_terrain(zone)) == "building")
    near = [min(s.distance(Point(x + 0.5, y + 0.5)) for s in shapes) for x, y in list(zip(xs, ys))[::7]]
    assert max(near) < 0.5


def test_the_same_seed_differs_between_zones_and_repeats_within_one() -> None:
    first, _ = generate_scenario("F1", 5, zone="bandra")
    again, _ = generate_scenario("F1", 5, zone="bandra")
    other, _ = generate_scenario("F1", 5, zone="dharavi")
    assert first == again
    assert first.map.source == "osm" and first.map.zone == "bandra"
    assert first.survivors != other.survivors


@pytest.mark.parametrize("zone", MAPPED)
def test_scripted_shaking_hits_ground_that_can_be_blocked(zone: str) -> None:
    manifest, truth = generate_scenario("F1", 3, zone=zone)
    cells = manifest.scheduled_events[0].cells
    assert len(set(cells)) == 3
    assert all(truth.base_terrain[y][x] in ("road", "open") for x, y in cells)


def test_an_unknown_zone_is_refused() -> None:
    with pytest.raises(ValueError, match="no zone"):
        Mission("F1", 1, "atlantis")
    with pytest.raises(ValueError, match="no mapped zone"):
        mapped_terrain(PRACTICE)


def test_loading_a_zone_twice_gives_independent_copies() -> None:
    first = mapped_terrain("andheri")
    first[0][0] = "rubble"
    assert mapped_terrain("andheri")[0][0] != "rubble"
