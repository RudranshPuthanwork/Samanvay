"""Paired statistics: bootstrap interval, Wilcoxon signed-rank test, Holm correction."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from scipy.stats import wilcoxon

ROUNDS = 10_000


@dataclass(frozen=True)
class Paired:
    """Mean of a minus b over the same scenarios."""

    n: int
    mean: float
    low: float
    high: float
    p: float
    better: int  # Scenarios on which a is ahead
    worse: int


def compare(a: list[float], b: list[float], seed: int = 0) -> Paired:
    """Compare two planners scenario by scenario."""
    if len(a) != len(b) or not a:
        raise ValueError("Paired samples need the same, non-zero length")
    delta: NDArray[np.float64] = np.asarray(a, dtype=np.float64) - np.asarray(b, dtype=np.float64)
    rows = np.random.default_rng(seed).integers(0, delta.size, size=(ROUNDS, delta.size))
    low, high = np.percentile(delta[rows].mean(axis=1), [2.5, 97.5])
    p = float(wilcoxon(delta, zero_method="wilcox").pvalue) if np.any(delta != 0.0) else 1.0
    return Paired(
        delta.size, float(delta.mean()), float(low), float(high), p, int((delta > 0).sum()), int((delta < 0).sum())
    )


def holm(p_values: list[float]) -> list[float]:
    """Holm's step-down correction for testing several baselines at once."""
    order = sorted(range(len(p_values)), key=lambda i: p_values[i])
    out = [1.0] * len(p_values)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(p_values) - rank) * p_values[i]))
        out[i] = running
    return out
