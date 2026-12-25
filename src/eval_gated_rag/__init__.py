"""Eval-gated RAG under poisoning: gate components scored against truth.

Stage 0 scaffold. The metrics module is real and tested; the corpus
builders, retrievers, gate components, generator adapter, and scorers
arrive in Stages 1 and 2 (SPEC sections 4, 5, and 9) and are not
stubbed here, so nothing in this package pretends to do work it does
not do.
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
