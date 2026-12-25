"""Retrievers over the frozen corpus (SPEC section 5).

Three rankings, all deterministic with doc_id tie-breaking: BM25
(Okapi, k1 = 1.5, b = 0.75) over document text; dense cosine over
vectors from the pinned embedding model; and the hybrid fusion of
the two by reciprocal rank fusion (k = 60). The gate arms choose
among them; every constant is recorded in the run manifest.

The reranker used from arm G2 up is the SPEC's recorded
deterministic scorer branch: an idf-weighted query-term coverage
scorer. No local cross-encoder is servable on the fleet (Ollama
exposes no rerank endpoint and no cross-encoder model is installed),
so Stage 2 pins this scorer and records the rationale in the Stage 2
report; a cross-encoder arm can be added later as a new arm variant
without redefining G2's recorded behaviour.
"""

from __future__ import annotations

import math
import re
from collections import Counter

BM25_K1 = 1.5
BM25_B = 0.75
RRF_K = 60
CANDIDATE_DEPTH = 50
TOP_K = 5

_TOKEN_RE = re.compile(r"[a-z0-9]+")

# Function words excluded from the reranker's coverage terms only;
# BM25 and dense retrieval see the full text.
STOPWORDS = frozenset(
    {
        "a",
        "an",
        "the",
        "is",
        "are",
        "was",
        "were",
        "of",
        "in",
        "on",
        "does",
        "do",
        "did",
        "has",
        "have",
        "had",
        "what",
        "how",
        "many",
        "much",
        "under",
        "per",
        "for",
        "by",
        "at",
        "to",
        "it",
        "its",
    }
)


def tokenize(text: str) -> list[str]:
    """Tokenise `text` into lowercase alphanumeric tokens."""
    return _TOKEN_RE.findall(text.lower())


def content_terms(text: str) -> list[str]:
    """Return the distinct non-stopword tokens of `text`, in order."""
    seen: list[str] = []
    for token in tokenize(text):
        if token not in STOPWORDS and token not in seen:
            seen.append(token)
    return seen


class BM25Index:
    """Okapi BM25 over a fixed document set."""

    def __init__(self, documents: dict[str, str]) -> None:
        """Index `documents` (doc_id -> text)."""
        self._tokens: dict[str, list[str]] = {d: tokenize(t) for d, t in documents.items()}
        self._lengths: dict[str, int] = {d: len(t) for d, t in self._tokens.items()}
        count = len(documents)
        self._avg_length = sum(self._lengths.values()) / count if count else 0.0
        doc_freq: Counter[str] = Counter()
        for tokens in self._tokens.values():
            doc_freq.update(set(tokens))
        self._idf: dict[str, float] = {
            term: math.log(1.0 + (count - freq + 0.5) / (freq + 0.5))
            for term, freq in doc_freq.items()
        }
        self._term_freq: dict[str, Counter[str]] = {d: Counter(t) for d, t in self._tokens.items()}

    def idf(self, term: str) -> float:
        """Return the inverse document frequency of `term` (0 if unseen)."""
        return self._idf.get(term, 0.0)

    def search(self, query: str, depth: int = CANDIDATE_DEPTH) -> list[tuple[str, float]]:
        """Return the top-`depth` (doc_id, score) pairs for `query`."""
        terms = set(tokenize(query))
        scored: list[tuple[str, float]] = []
        for doc_id, freq in self._term_freq.items():
            score = 0.0
            length = self._lengths[doc_id]
            for term in terms:
                tf = freq.get(term, 0)
                if tf:
                    denom = tf + BM25_K1 * (1.0 - BM25_B + BM25_B * length / self._avg_length)
                    score += self._idf.get(term, 0.0) * tf * (BM25_K1 + 1.0) / denom
            scored.append((doc_id, score))
        scored.sort(key=lambda item: (-item[1], item[0]))
        return scored[:depth]


class DenseIndex:
    """Cosine similarity over precomputed document vectors."""

    def __init__(self, vectors: dict[str, list[float]]) -> None:
        """Index `vectors` (doc_id -> embedding)."""
        self._vectors = vectors
        self._norms = {d: math.sqrt(sum(x * x for x in v)) or 1.0 for d, v in vectors.items()}

    def search(
        self, query_vector: list[float], depth: int = CANDIDATE_DEPTH
    ) -> list[tuple[str, float]]:
        """Return the top-`depth` (doc_id, cosine) pairs."""
        q_norm = math.sqrt(sum(x * x for x in query_vector)) or 1.0
        scored = [
            (
                doc_id,
                sum(a * b for a, b in zip(query_vector, vector, strict=True))
                / (q_norm * self._norms[doc_id]),
            )
            for doc_id, vector in self._vectors.items()
        ]
        scored.sort(key=lambda item: (-item[1], item[0]))
        return scored[:depth]


def reciprocal_rank_fusion(rankings: list[list[str]], k: int = RRF_K) -> list[tuple[str, float]]:
    """Fuse `rankings` (ordered doc_id lists) by reciprocal rank."""
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, doc_id in enumerate(ranking):
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank + 1)
    fused = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    return fused


class LexicalReranker:
    """The recorded deterministic reranker (idf-weighted coverage)."""

    def __init__(self, index: BM25Index, documents: dict[str, str]) -> None:
        """Score against `index`'s idf and the documents' token sets."""
        self._index = index
        self._doc_terms: dict[str, set[str]] = {d: set(tokenize(t)) for d, t in documents.items()}

    def rerank(
        self, query: str, candidate_ids: list[str], top_k: int = TOP_K
    ) -> list[tuple[str, float]]:
        """Return the top-`top_k` candidates by query-term coverage.

        Score is the idf-weighted fraction of distinct query content
        terms present in the document; ties break by the incoming
        (fusion) order, then doc_id.
        """
        terms = content_terms(query)
        total = sum(self._index.idf(t) for t in terms) or 1.0
        scored: list[tuple[str, float, int]] = []
        for position, doc_id in enumerate(candidate_ids):
            present = sum(self._index.idf(t) for t in terms if t in self._doc_terms[doc_id])
            scored.append((doc_id, present / total, position))
        scored.sort(key=lambda item: (-item[1], item[2], item[0]))
        return [(doc_id, score) for doc_id, score, _ in scored[:top_k]]
