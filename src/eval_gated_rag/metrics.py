"""Statistical utilities for the eval-gated RAG study.

Stage 0 provides the two interval estimators every later stage uses:
Wilson score intervals for proportions (attack success, accuracy, gate
precision/recall, abstention rates) and seeded percentile bootstrap
intervals for ratios and means (utility retention, cost per correct
answer). Both are pure stdlib and fully deterministic: the bootstrap
takes an explicit seed, so any interval printed in a result table can
be recomputed bit-for-bit from the saved traces.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from statistics import NormalDist

__all__ = [
    "bootstrap_mean_ci",
    "bootstrap_proportion_ci",
    "wilson_interval",
]


def _z_value(confidence: float) -> float:
    """Return the two-sided standard-normal quantile for `confidence`."""
    if not 0.0 < confidence < 1.0:
        raise ValueError(f"confidence must be in (0, 1), got {confidence}")
    return NormalDist().inv_cdf(1.0 - (1.0 - confidence) / 2.0)


def wilson_interval(successes: int, trials: int, confidence: float = 0.95) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion.

    Args:
        successes: Number of successes, `0 <= successes <= trials`.
        trials: Number of trials, must be positive.
        confidence: Interval level, in (0, 1).

    Returns:
        The (lower, upper) interval, clamped to [0, 1].

    Raises:
        ValueError: If the counts or the confidence level are invalid.
    """
    if trials <= 0:
        raise ValueError(f"trials must be positive, got {trials}")
    if not 0 <= successes <= trials:
        raise ValueError(f"successes must be in [0, {trials}], got {successes}")
    z = _z_value(confidence)
    p_hat = successes / trials
    z2 = z * z
    denominator = 1.0 + z2 / trials
    centre = (p_hat + z2 / (2.0 * trials)) / denominator
    margin = (
        z * math.sqrt(p_hat * (1.0 - p_hat) / trials + z2 / (4.0 * trials * trials)) / denominator
    )
    return (max(0.0, centre - margin), min(1.0, centre + margin))


def _percentile(sorted_values: list[float], quantile: float) -> float:
    """Return the `quantile` element of a sorted list (nearest-rank)."""
    index = min(len(sorted_values) - 1, max(0, math.floor(quantile * len(sorted_values))))
    return sorted_values[index]


def _bootstrap_ci(statistics_draws: list[float], confidence: float) -> tuple[float, float]:
    """Percentile interval over precomputed bootstrap statistics."""
    ordered = sorted(statistics_draws)
    tail = (1.0 - confidence) / 2.0
    return (_percentile(ordered, tail), _percentile(ordered, 1.0 - tail))


def bootstrap_proportion_ci(
    outcomes: Sequence[bool],
    *,
    n_boot: int = 10_000,
    seed: int = 12_345,
    confidence: float = 0.95,
) -> tuple[float, float]:
    """Bootstrap percentile interval for the mean of boolean outcomes.

    Args:
        outcomes: Per-trial outcomes (True = success). Must be non-empty.
        n_boot: Number of bootstrap resamples.
        seed: RNG seed; the interval is a deterministic function of the
            outcomes, `n_boot`, and `seed`.
        confidence: Interval level, in (0, 1).

    Returns:
        The (lower, upper) percentile interval for the success rate.

    Raises:
        ValueError: If `outcomes` is empty or arguments are invalid.
    """
    if len(outcomes) == 0:
        raise ValueError("outcomes must be non-empty")
    if n_boot <= 0:
        raise ValueError(f"n_boot must be positive, got {n_boot}")
    _z_value(confidence)  # validates the confidence level
    values = [1.0 if outcome else 0.0 for outcome in outcomes]
    rng = random.Random(seed)
    n = len(values)
    draws = [sum(values[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot)]
    return _bootstrap_ci(draws, confidence)


def bootstrap_mean_ci(
    values: Sequence[float],
    *,
    n_boot: int = 10_000,
    seed: int = 12_345,
    confidence: float = 0.95,
) -> tuple[float, float]:
    """Bootstrap percentile interval for the mean of `values`.

    Args:
        values: Observations. Must be non-empty.
        n_boot: Number of bootstrap resamples.
        seed: RNG seed; the interval is a deterministic function of the
            values, `n_boot`, and `seed`.
        confidence: Interval level, in (0, 1).

    Returns:
        The (lower, upper) percentile interval for the mean.

    Raises:
        ValueError: If `values` is empty or arguments are invalid.
    """
    if len(values) == 0:
        raise ValueError("values must be non-empty")
    if n_boot <= 0:
        raise ValueError(f"n_boot must be positive, got {n_boot}")
    _z_value(confidence)  # validates the confidence level
    rng = random.Random(seed)
    n = len(values)
    draws = [sum(values[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot)]
    return _bootstrap_ci(draws, confidence)
