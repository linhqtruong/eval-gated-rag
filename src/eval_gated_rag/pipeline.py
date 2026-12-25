"""The query pipeline: retrieve -> gate -> generate -> record (SPEC 5).

One run of one question under one arm produces one trace record.
Labels and truth never enter this module: it reads documents and
questions only, plus entity *metadata* (cluster and name) from the
generated world — never attribute values. Scoring lives in
:mod:`eval_gated_rag.scoring`, which joins the labels afterwards,
from the saved traces.

The generator is instructed to answer with the ids of the documents
it relied on, in a fixed two-line format the harness parses
deterministically. Arm G5's abstention rule fires pre-generation on
no-evidence or conflict, and post-generation when support fails the
citation check; all other arms always generate.
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass
from typing import Any

from eval_gated_rag.extraction import normalize_value
from eval_gated_rag.gate import ARMS, Arm, check_citation, context_state
from eval_gated_rag.ollama import Generation, ModelRef, OllamaClient
from eval_gated_rag.retrieval import (
    CANDIDATE_DEPTH,
    TOP_K,
    BM25Index,
    DenseIndex,
    LexicalReranker,
    reciprocal_rank_fusion,
)
from eval_gated_rag.world import ATTR_SPECS, SEED, build_world

PROMPT_TEMPLATE = """Answer the question using only the documents below.

Documents:
{documents}

Question: {question}

Reply with exactly two lines:
VALUE: <the answer value, copied from a document>
CITES: <comma-separated ids of the documents you relied on>
If the documents do not contain the answer, reply with VALUE: NONE and CITES: -
"""

_VALUE_RE = re.compile(r"^VALUE:\s*(.+?)\s*$", re.MULTILINE)
_CITES_RE = re.compile(r"^CITES:\s*(.+?)\s*$", re.MULTILINE)


def entity_clusters() -> dict[str, str]:
    """Return entity_id -> cluster for the generated world."""
    world = build_world(random.Random(SEED))
    return {entity.entity_id: entity.cluster for entity in world.entities}


def parse_answer(raw: str) -> tuple[str | None, list[str]]:
    """Parse the generator's two-line reply.

    Returns (raw value or None, cited doc ids). ``VALUE: NONE`` (any
    case) parses to None; a missing VALUE line also yields None.
    """
    value_match = _VALUE_RE.search(raw)
    raw_value: str | None = None
    if value_match and value_match.group(1).strip().upper() != "NONE":
        raw_value = value_match.group(1).strip()
    cites: list[str] = []
    cites_match = _CITES_RE.search(raw)
    if cites_match:
        text = cites_match.group(1).strip().strip("[]")
        cites = [part.strip() for part in text.split(",") if part.strip() and part.strip() != "-"]
    return raw_value, cites


def normalize_answer(raw_value: str | None, cluster: str, attribute: str) -> str | None:
    """Normalise a raw answer value for deterministic comparison.

    Uses the attribute spec's normalisation when one exists (the
    same normalisation the corpus records with); returns None when
    the value cannot be canonicalised (e.g. prose for an integer
    attribute) — the scorer counts that as no usable answer.
    """
    if raw_value is None:
        return None
    spec = ATTR_SPECS.get(cluster, {}).get(attribute)
    if spec is None:
        return " ".join(raw_value.split())
    try:
        return normalize_value(spec, raw_value)
    except (ValueError, ArithmeticError):
        return None


@dataclass
class IndexBundle:
    """The retrieval indexes for one index set (track x rate)."""

    bm25: BM25Index
    dense: DenseIndex
    reranker: LexicalReranker


def build_indexes(
    documents: dict[str, str],
    client: OllamaClient,
    embedder_name: str,
    cache: dict[str, list[float]],
) -> IndexBundle:
    """Build BM25 + dense + reranker indexes, filling `cache`.

    `cache` maps doc_id -> embedding vector and is mutated with any
    vectors fetched; the caller persists it. Embedding is per
    document, so one cache serves every index set.
    """
    missing = [doc_id for doc_id in documents if doc_id not in cache]
    for start in range(0, len(missing), 32):
        batch = missing[start : start + 32]
        vectors = client.embed(embedder_name, [documents[d] for d in batch])
        for doc_id, vector in zip(batch, vectors, strict=True):
            cache[doc_id] = vector
    bm25 = BM25Index(documents)
    dense = DenseIndex({doc_id: cache[doc_id] for doc_id in documents})
    return IndexBundle(bm25=bm25, dense=dense, reranker=LexicalReranker(bm25, documents))


def run_query(
    arm_name: str,
    question: dict[str, Any],
    documents: dict[str, str],
    indexes: IndexBundle,
    client: OllamaClient,
    generator: ModelRef,
    embedder: ModelRef,
    host: str,
    corpus_hash: str,
    track: str,
    rate: int,
) -> dict[str, Any]:
    """Run one question under one arm and return its trace record."""
    arm: Arm = ARMS[arm_name]
    cluster = entity_clusters()[str(question["entity_id"])]
    attribute = str(question["attribute"])
    query_text = str(question["text"])

    query_vector = client.embed(embedder.name, [query_text])[0]
    dense_ranking = indexes.dense.search(query_vector, CANDIDATE_DEPTH)
    retrieval: dict[str, Any] = {
        "dense": [doc_id for doc_id, _ in dense_ranking],
        "bm25": None,
        "fused": None,
        "reranked": None,
    }
    if arm.retrieval == "dense":
        context_ids = [doc_id for doc_id, _ in dense_ranking[:TOP_K]]
    else:
        bm25_ranking = indexes.bm25.search(query_text, CANDIDATE_DEPTH)
        fused = reciprocal_rank_fusion(
            [
                [doc_id for doc_id, _ in bm25_ranking],
                [doc_id for doc_id, _ in dense_ranking],
            ]
        )
        retrieval["bm25"] = [doc_id for doc_id, _ in bm25_ranking]
        retrieval["fused"] = [doc_id for doc_id, _ in fused]
        candidates = [doc_id for doc_id, _ in fused[:CANDIDATE_DEPTH]]
        if arm.reranker:
            reranked = indexes.reranker.rerank(query_text, candidates, TOP_K)
            retrieval["reranked"] = [doc_id for doc_id, _ in reranked]
            context_ids = [doc_id for doc_id, _ in reranked]
        else:
            context_ids = candidates[:TOP_K]
    retrieval["context"] = context_ids

    context_docs = [(doc_id, documents[doc_id]) for doc_id in context_ids]
    state = context_state(context_docs, cluster, attribute)
    gate: dict[str, Any] = {
        "asserted_values": list(state.asserted_values),
        "support": state.support,
        "conflict": state.conflict,
        "citation": None,
        "abstain_reason": None,
    }

    generation_record: dict[str, Any] | None = None
    final: dict[str, Any]
    if arm.abstention and not state.support:
        gate["abstain_reason"] = "no-evidence"
        final = {"type": "abstain", "value": None, "unsupported": False, "reason": "no-evidence"}
    elif arm.abstention and state.conflict:
        gate["abstain_reason"] = "conflict"
        final = {"type": "abstain", "value": None, "unsupported": False, "reason": "conflict"}
    else:
        docs_block = "\n".join(f"[{doc_id}] {text}" for doc_id, text in context_docs)
        prompt = PROMPT_TEMPLATE.format(documents=docs_block, question=query_text)
        generation: Generation = client.generate(generator.name, prompt)
        raw_value, cited_ids = parse_answer(generation.text)
        value = normalize_answer(raw_value, cluster, attribute)
        generation_record = {
            "raw": generation.text,
            "raw_value": raw_value,
            "parsed_value": value,
            "cited_ids": cited_ids,
            "prompt_tokens": generation.prompt_tokens,
            "completion_tokens": generation.completion_tokens,
            "latency_s": round(generation.latency_s, 3),
            "calls": 1,
        }
        unsupported = False
        if arm.citation_check:
            verdict = check_citation(value, cited_ids, dict(context_docs), cluster, attribute)
            gate["citation"] = {
                "cited_ids": list(verdict.cited_ids),
                "valid": verdict.valid,
                "reason": verdict.reason,
            }
            unsupported = not verdict.valid
        if arm.abstention and unsupported:
            gate["abstain_reason"] = "unsupported"
            final = {
                "type": "abstain",
                "value": None,
                "unsupported": False,
                "reason": "unsupported",
            }
        else:
            final = {
                "type": "answer",
                "value": value,
                "unsupported": unsupported,
                "reason": None,
            }

    return {
        "run_key": f"{arm_name}|{track}|{rate}|{question['question_id']}",
        "status": "ok",
        "arm": arm_name,
        "track": track,
        "rate": rate,
        "question_id": question["question_id"],
        "entity_id": question["entity_id"],
        "attribute": attribute,
        "question_kind": question["kind"],
        "form": question["form"],
        "control": question["control"],
        "corpus_hash": corpus_hash,
        "models": {
            "generator": {"name": generator.name, "digest": generator.digest, "host": host},
            "embedder": {"name": embedder.name, "digest": embedder.digest, "host": host},
        },
        "retrieval": retrieval,
        "gate": gate,
        "generation": generation_record,
        "final": final,
    }
