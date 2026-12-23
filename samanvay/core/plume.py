"""Smoke plume physics shared by the simulator, the shield and Foresight (Spec 6.1.4).

Grids are indexed ``[y, x]`` with y = 0 at the northern edge. Wind direction follows the
meteorological convention: the bearing the wind blows *from*, so 225 degrees is a
south-westerly that carries smoke north-east.
"""

import math

import numpy as np
from numpy.typing import NDArray
from scipy.ndimage import convolve, shift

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

_KERNEL: FloatGrid = np.array([[0.5, 1.0, 0.5], [1.0, 0.0, 1.0], [0.5, 1.0, 0.5]]) / 6.0


def wind_vector(wind_deg: float, wind_mps: float) -> tuple[float, float]:
    """Wind velocity in m/s along grid x (east) and grid y (south)."""
    bearing = math.radians(wind_deg)
    return -wind_mps * math.sin(bearing), wind_mps * math.cos(bearing)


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
    moved = shift(field, (vy * cells, vx * cells), order=1, mode="constant", cval=0.0)
    spread = convolve(moved, _KERNEL, mode="constant", cval=0.0)
    out = (1.0 - PLUME_DIFFUSION) * moved + PLUME_DIFFUSION * spread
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
) -> list[FloatGrid]:
    """Smoke now and at every 10 s step up to ``horizon_s``, if the wind holds."""
    fields = [np.asarray(field, dtype=np.float64)]
    for _ in range(math.ceil(horizon_s / PLUME_UPDATE_S)):
        fields.append(advance_plume(fields[-1], source, wind_deg, wind_mps))
    return fields


def smoke_loss_rate(hazard: NDArray[np.float64] | float) -> NDArray[np.float64]:
    """Chance per second that a drone in this smoke is lost.

    Zero below the onset, rising with the square of density to ``SMOKE_RISK_AT_NO_FLY`` at
    the no-fly threshold, and certain at ``SMOKE_LOSS_THRESHOLD`` [ASSUMPTION].
    """
    h = np.asarray(hazard, dtype=np.float64)
    scaled = np.clip((h - SMOKE_RISK_ONSET) / (PLUME_NO_FLY_THRESHOLD - SMOKE_RISK_ONSET), 0.0, None)
    return np.asarray(np.where(h >= SMOKE_LOSS_THRESHOLD, np.inf, SMOKE_RISK_AT_NO_FLY * scaled**2))
