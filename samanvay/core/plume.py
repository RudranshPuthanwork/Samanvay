"""Smoke plume physics shared by the simulator, the shield and Foresight (Spec 6.1.4).

Grids are indexed ``[y, x]`` with y = 0 at the northern edge. Wind direction follows the
meteorological convention: the bearing the wind blows *from*, so 225 degrees is a
south-westerly that carries smoke north-east.
"""

import math

import numpy as np
from numpy.typing import NDArray

from samanvay.core.constants import (
    CELL_METERS,
    PLUME_DIFFUSION,
    PLUME_DRIFT_FRACTION,
    PLUME_EMISSION,
    PLUME_HALF_LIFE_S,
    PLUME_NO_FLY_THRESHOLD,
    PLUME_UPDATE_S,
    SMOKE_LOSS_THRESHOLD,
    SMOKE_RISK_AT_NO_FLY,
    SMOKE_RISK_ONSET,
)

FloatGrid = NDArray[np.float64]


def wind_vector(wind_deg: float, wind_mps: float) -> tuple[float, float]:
    """Wind velocity in m/s along grid x (east) and grid y (south)."""
    bearing = math.radians(wind_deg)
    return -wind_mps * math.sin(bearing), wind_mps * math.cos(bearing)


def _drift(field: FloatGrid, dy: float, dx: float) -> FloatGrid:
    """Move a field by a fraction of a cell or more, with clean air coming in at the edges."""
    margin = math.ceil(max(abs(dy), abs(dx))) + 1
    wide = np.pad(field, margin)
    top, left = math.floor(-dy), math.floor(-dx)
    fy, fx = -dy - top, -dx - left
    rows, cols = field.shape
    y, x = margin + top, margin + left
    upper = (1.0 - fx) * wide[y : y + rows, x : x + cols] + fx * wide[y : y + rows, x + 1 : x + cols + 1]
    lower = (1.0 - fx) * wide[y + 1 : y + rows + 1, x : x + cols] + fx * wide[
        y + 1 : y + rows + 1, x + 1 : x + cols + 1
    ]
    return np.asarray((1.0 - fy) * upper + fy * lower, dtype=np.float64)


def _neighbours(field: FloatGrid) -> FloatGrid:
    """Average of the eight cells around each cell; corners count half."""
    wide = np.pad(field, 1)
    across = 0.5 * (wide[:, :-2] + wide[:, 2:]) + wide[:, 1:-1]
    return np.asarray((across[:-2] + across[2:] + wide[1:-1, :-2] + wide[1:-1, 2:]) / 6.0, dtype=np.float64)


def advance_plume(
    field: FloatGrid,
    source: tuple[int, int] | None,
    wind_deg: float,
    wind_mps: float,
    emission: float = PLUME_EMISSION,
) -> FloatGrid:
    """Advance the smoke by one 10 s update: drift with the wind, spread, thin out, emit."""
    vx, vy = wind_vector(wind_deg, wind_mps)
    cells = PLUME_DRIFT_FRACTION * PLUME_UPDATE_S / CELL_METERS
    moved = _drift(field, vy * cells, vx * cells)
    out = (1.0 - PLUME_DIFFUSION) * moved + PLUME_DIFFUSION * _neighbours(moved)
    out *= 0.5 ** (PLUME_UPDATE_S / PLUME_HALF_LIFE_S)
    if source is not None:
        sx, sy = source
        emission *= 0.5 + wind_mps / 8.0  # Wind feeds the fire
        out[max(0, sy - 2) : sy + 3, max(0, sx - 2) : sx + 3] += emission * 0.2
        out[max(0, sy - 1) : sy + 2, max(0, sx - 1) : sx + 2] += emission * 0.4
    return np.asarray(np.clip(out, 0.0, 1.0), dtype=np.float64)


def forecast_plume(
    field: FloatGrid,
    source: tuple[int, int] | None,
    wind_deg: float,
    wind_mps: float,
    horizon_s: float,
    strength: float = 1.0,
) -> list[FloatGrid]:
    """Smoke now and at every 10 s step up to ``horizon_s``, if the wind holds."""
    fields = [np.asarray(field, dtype=np.float64)]
    for _ in range(math.ceil(horizon_s / PLUME_UPDATE_S)):
        fields.append(advance_plume(fields[-1], source, wind_deg, wind_mps, strength * PLUME_EMISSION))
    return fields


def smoke_loss_rate(hazard: NDArray[np.float64] | float) -> NDArray[np.float64]:
    """Chance per second that a drone in this smoke is lost.

    Zero below the onset, rising with the square of density to ``SMOKE_RISK_AT_NO_FLY`` at
    the no-fly threshold, and certain at ``SMOKE_LOSS_THRESHOLD`` [ASSUMPTION].
    """
    h = np.asarray(hazard, dtype=np.float64)
    scaled = np.clip((h - SMOKE_RISK_ONSET) / (PLUME_NO_FLY_THRESHOLD - SMOKE_RISK_ONSET), 0.0, None)
    return np.asarray(np.where(h >= SMOKE_LOSS_THRESHOLD, np.inf, SMOKE_RISK_AT_NO_FLY * scaled**2))
