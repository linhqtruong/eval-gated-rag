"""Deterministic value extraction over the corpus's attribute patterns.

The contradiction check in SPEC section 5 needs to know which value
a document asserts for an attribute. That extraction is a mechanism
over the attribute patterns declared in
:mod:`eval_gated_rag.world` — value shapes plus label anchors — and
never consults the truth table. Stage 1 proves the mechanism on
held-out surface forms (SPEC section 12): forms generated for the
extraction test set only, never used in the corpus proper.

Extracted values are returned in canonical string form (see
:func:`normalize_value`) so they compare directly against the
canonical forms recorded in the corpus labels and manifest.
"""

from __future__ import annotations

import re

from eval_gated_rag.world import ATTR_SPECS, AttrSpec


def normalize_value(spec: AttrSpec, text: str) -> str:
    """Return the canonical string form of a raw extracted value.

    Integers and money lose thousands separators and currency marks;
    years are kept as their four digits; names collapse internal
    whitespace. The same normalisation is applied when the corpus
    records a value, so comparisons are exact string comparisons.
    """
    cleaned = text.strip().strip(".").replace(",", "").replace("$", "")
    cleaned = " ".join(cleaned.split())
    if spec.kind in ("int", "money"):
        return str(int(cleaned))
    if spec.kind == "year":
        return cleaned[:4]
    return cleaned


def canonical_value(spec: AttrSpec, value: int | str) -> str:
    """Return the canonical string form of a truth-table value."""
    return normalize_value(spec, str(value))


def extract_value(text: str, cluster: str, attribute: str) -> str | None:
    """Extract the value `text` asserts for `attribute`, or None.

    Tries the attribute's patterns in their declared order and
    returns the first capture, normalised. Returns None when the
    text asserts no value for the attribute in any known form.
    """
    spec = ATTR_SPECS[cluster][attribute]
    for pattern in spec.patterns:
        match = re.search(pattern, text)
        if match:
            return normalize_value(spec, match.group(1))
    return None
