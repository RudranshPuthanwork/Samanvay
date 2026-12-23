"""Turn the cached OpenStreetMap zones into the grids the simulation runs on.

    uv pip install pmtiles mapbox-vector-tile
    python scripts/build_zone_grids.py

Reads public/zones/*.json (buildings and roads) and public/mumbai.pmtiles (water), and writes
samanvay/core/zones_data/*.txt. Needs no internet. One letter is one 10 m cell:

    b  building: footprints cover at least half the cell
    r  road: a road or path runs at least 4 m through the cell. A road beats a building, because
       at this cell size a 6 m lane between two houses would otherwise disappear.
    w  water: covers at least half the cell
    .  open ground, which also means "nothing mapped here"
    B  the base. The cells around it are cleared as a staging yard. That yard is invented.
"""

import gzip
import json
import math
from pathlib import Path

import mapbox_vector_tile
from pmtiles.reader import MmapSource, Reader
from shapely import STRtree, box, make_valid
from shapely.geometry import LineString, Polygon, shape
from shapely.ops import transform, unary_union

from samanvay.core.constants import BASE_COORDINATES, GRID_HEIGHT, GRID_WIDTH
from samanvay.core.coords import ZoneTransform

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "samanvay" / "core" / "zones_data"
BUILDING_SHARE = 0.5
WATER_SHARE = 0.5
ROAD_CELLS = 0.4  # Length of road inside the cell, in cell widths
YARD_RADIUS = 2


def water_in_grid(reader: Reader, zone: ZoneTransform):
    """Water polygons from the offline map, in grid units."""
    zoom = reader.header()["max_zoom"]
    count = 2**zoom

    def tile_of(lon: float, lat: float) -> tuple[int, int]:
        y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2
        return int((lon + 180) / 360 * count), int(y * count)

    bounds = zone.get_bbox_lonlat()
    x0, y0 = tile_of(bounds["west"], bounds["north"])
    x1, y1 = tile_of(bounds["east"], bounds["south"])
    found = []
    for tx in range(x0, x1 + 1):
        for ty in range(y0, y1 + 1):
            raw = reader.get(zoom, tx, ty)
            layer = mapbox_vector_tile.decode(gzip.decompress(raw)).get("water") if raw else None
            if layer is None:
                continue
            size = layer["extent"]

            def to_grid(x: float, y: float, tx: int = tx, ty: int = ty, size: int = size) -> tuple[float, float]:
                lon = (tx + x / size) / count * 360 - 180
                lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (ty + 1 - y / size) / count))))
                return zone.lonlat_to_grid(lon, lat)

            for feature in layer["features"]:
                geometry = shape(feature["geometry"])
                if geometry.geom_type in ("Polygon", "MultiPolygon"):
                    found.append(make_valid(transform(lambda xs, ys: to_grid(xs, ys), geometry)))
    return unary_union(found)


def build(zone_id: str, reader: Reader) -> list[str]:
    data = json.loads((ROOT / "public" / "zones" / f"{zone_id}.json").read_text(encoding="utf-8"))
    footprints = unary_union([make_valid(Polygon(b["coords"])) for b in data["buildings"] if len(b["coords"]) > 3])
    roads = [LineString(r["coords"]) for r in data["roads"] if len(r["coords"]) > 1]
    tree = STRtree(roads)
    water = water_in_grid(reader, ZoneTransform(*data["center"]))
    rows = []
    for y in range(GRID_HEIGHT):
        row = ""
        for x in range(GRID_WIDTH):
            cell = box(x, y, x + 1, y + 1)
            length = max((roads[i].intersection(cell).length for i in tree.query(cell)), default=0.0)
            if (x, y) == BASE_COORDINATES:
                row += "B"
            elif max(abs(x - BASE_COORDINATES[0]), abs(y - BASE_COORDINATES[1])) <= YARD_RADIUS:
                row += "."
            elif length >= ROAD_CELLS:
                row += "r"
            elif footprints.intersection(cell).area >= BUILDING_SHARE:
                row += "b"
            elif water.intersection(cell).area >= WATER_SHARE:
                row += "w"
            else:
                row += "."
        rows.append(row)
    return rows


def main() -> None:
    OUT.mkdir(exist_ok=True)
    with (ROOT / "public" / "mumbai.pmtiles").open("rb") as handle:
        reader = Reader(MmapSource(handle))
        for path in sorted((ROOT / "public" / "zones").glob("*.json")):
            rows = build(path.stem, reader)
            (OUT / f"{path.stem}.txt").write_text("\n".join(rows) + "\n", encoding="ascii", newline="\n")
            text = "".join(rows)
            counts = {name: text.count(key) for name, key in (("building", "b"), ("road", "r"), ("water", "w"))}
            print(path.stem, counts)


if __name__ == "__main__":
    main()
