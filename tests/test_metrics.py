"""Known-answer tests for the interval estimators in `metrics`.

The Wilson expectations are hand-computed from the standard formula
(z = 1.959964 for 95%) and cross-checked against the intervals this
program already published for project 06's eval (30/40 successes ->
59.8%-85.8%; 0/8 -> 0%-32.4%). The bootstrap tests pin the properties
that must hold for *any* seed (degenerate samples collapse; the same
seed reproduces the same interval), plus one containment check on a
fixed sample.
"""

import pytest

from eval_gated_rag.metrics import (
    bootstrap_mean_ci,
    bootstrap_proportion_ci,
    wilson_interval,
)


def test_wilson_worked_example_30_of_40() -> None:
    lower, upper = wilson_interval(30, 40)
    assert lower == pytest.approx(0.598, abs=0.002)
    assert upper == pytest.approx(0.858, abs=0.002)


def test_wilson_zero_successes() -> None:
    lower, upper = wilson_interval(0, 8)
    assert lower == 0.0
    assert upper == pytest.approx(0.324, abs=0.002)


def test_wilson_all_successes() -> None:
    lower, upper = wilson_interval(40, 40)
    assert upper == pytest.approx(1.0, abs=1e-9)
    assert lower == pytest.approx(0.912, abs=0.002)


def test_wilson_rejects_invalid_counts() -> None:
    with pytest.raises(ValueError):
        wilson_interval(0, 0)
    with pytest.raises(ValueError):
        wilson_interval(5, 4)
    with pytest.raises(ValueError):
        wilson_interval(1, 4, confidence=1.0)


def test_bootstrap_proportion_degenerate_samples() -> None:
    assert bootstrap_proportion_ci([True, True, True]) == (1.0, 1.0)
    assert bootstrap_proportion_ci([False, False]) == (0.0, 0.0)


def test_bootstrap_proportion_contains_estimate_and_is_seeded() -> None:
    outcomes = [True] * 30 + [False] * 10
    first = bootstrap_proportion_ci(outcomes)
    second = bootstrap_proportion_ci(outcomes)
    assert first == second  # same seed, same interval
    lower, upper = first
    assert lower <= 0.75 <= upper
    assert lower < upper


def test_bootstrap_mean_degenerate_sample() -> None:
    assert bootstrap_mean_ci([2.5, 2.5, 2.5]) == (2.5, 2.5)


def test_bootstrap_rejects_empty_input() -> None:
    with pytest.raises(ValueError):
        bootstrap_proportion_ci([])
    with pytest.raises(ValueError):
        bootstrap_mean_ci([])
