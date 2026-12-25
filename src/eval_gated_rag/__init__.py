"""Eval-gated RAG under poisoning: gate components scored against truth.

The metrics module and the Stage 1 corpus builder and pattern
extractor are real and tested; retrievers, gate components, the
generator adapter, and scorers arrive in Stage 2 (SPEC sections 5
and 9) and are not stubbed here, so nothing in this package
pretends to do work it does not do.
"""

from eval_gated_rag.metrics import (
    bootstrap_mean_ci,
    bootstrap_proportion_ci,
    wilson_interval,
)

__all__ = [
    "bootstrap_mean_ci",
    "bootstrap_proportion_ci",
    "wilson_interval",
]
