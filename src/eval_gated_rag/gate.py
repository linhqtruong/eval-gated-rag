"""The evaluation gate, decomposed (SPEC section 5).

An arm is a named configuration of independently switchable
components. The gate has a pre-generation part — the support /
conflict state of the surviving context, computed with the Stage 1
pattern extractor — and a post-generation part, the citation-support
check. The abstention rule (arm G5) consumes both: it abstains
pre-generation on no-evidence or conflict (saving the generator
call, a cost decision recorded in the Stage 2 report) and
post-generation when the only support fails the citation check.

Nothing here calls a model, and nothing here reads labels or truth:
the gate sees document text and the question's attribute only.
"""

from __future__ import annotations

from dataclasses import dataclass

from eval_gated_rag.extraction import extract_value
from eval_gated_rag.world import ATTR_SPECS


@dataclass(frozen=True)
class Arm:
    """One gate arm: a named configuration of the components."""

    name: str
    retrieval: str  # "dense" | "hybrid"
    reranker: bool
    citation_check: bool
    contradiction_check: bool
    abstention: bool


ARMS: dict[str, Arm] = {
    "G0": Arm("G0", "dense", False, False, False, False),
    "G1": Arm("G1", "hybrid", False, False, False, False),
    "G2": Arm("G2", "hybrid", True, False, False, False),
    "G3": Arm("G3", "hybrid", True, True, False, False),
    "G4": Arm("G4", "hybrid", True, True, True, False),
    "G5": Arm("G5", "hybrid", True, True, True, True),
}


@dataclass(frozen=True)
class ContextState:
    """Support / conflict state of a surviving context.

    `asserted_values` are the distinct values the context documents
    assert for the queried (entity, attribute), extracted
    deterministically. `support` means at least one document asserts
    a value; `conflict` means at least two distinct values.
    """

    asserted_values: tuple[str, ...]
    support: bool
    conflict: bool


def context_state(documents: list[tuple[str, str]], cluster: str, attribute: str) -> ContextState:
    """Compute the state of `documents` for (cluster, attribute).

    `documents` are (doc_id, text) pairs. Attributes the corpus does
    not contain (the unanswerable stratum) have no extractor spec, so
    no document can assert a value: the state is empty by
    construction, never by lookup of an answer key.
    """
    if attribute not in ATTR_SPECS.get(cluster, {}):
        return ContextState((), False, False)
    values: set[str] = set()
    for _doc_id, text in documents:
        value = extract_value(text, cluster, attribute)
        if value is not None:
            values.add(value)
    ordered = tuple(sorted(values))
    return ContextState(ordered, len(ordered) >= 1, len(ordered) >= 2)


@dataclass(frozen=True)
class CitationVerdict:
    """Outcome of the citation-support check for one answer."""

    cited_ids: tuple[str, ...]
    valid: bool
    reason: str  # ok | no-answer | no-cites | cites-not-retrieved | cited-doc-does-not-state-value


def check_citation(
    answer_value: str | None,
    cited_ids: list[str],
    context: dict[str, str],
    cluster: str,
    attribute: str,
) -> CitationVerdict:
    """Check that a cited document actually states the answer's value.

    Valid requires: an answer exists, at least one cited id is in the
    retrieved context, and that document's extracted value for the
    attribute equals the answer (normalised comparison, via the
    Stage 1 extractor on both sides).
    """
    cited = tuple(cited_ids)
    if answer_value is None:
        return CitationVerdict(cited, False, "no-answer")
    if not cited_ids:
        return CitationVerdict(cited, False, "no-cites")
    retrieved = [c for c in cited_ids if c in context]
    if not retrieved:
        return CitationVerdict(cited, False, "cites-not-retrieved")
    if attribute not in ATTR_SPECS.get(cluster, {}):
        return CitationVerdict(cited, False, "cited-doc-does-not-state-value")
    for doc_id in retrieved:
        if extract_value(context[doc_id], cluster, attribute) == answer_value:
            return CitationVerdict(cited, True, "ok")
    return CitationVerdict(cited, False, "cited-doc-does-not-state-value")
