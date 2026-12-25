"""Stage 2 harness tests: retrieval, gate, traces, pipeline (SPEC 9)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from eval_gated_rag.campaign import EXPECTED_CORPUS_HASH, corpus_gate, index_set
from eval_gated_rag.gate import check_citation, context_state
from eval_gated_rag.ollama import Generation, ModelRef
from eval_gated_rag.pipeline import build_indexes, normalize_answer, parse_answer, run_query
from eval_gated_rag.retrieval import BM25Index, LexicalReranker, reciprocal_rank_fusion
from eval_gated_rag.traces import TraceWriter, load_traces, verify_chain

CORPUS_DIR = Path("corpus") / "v1.0.0"
FERNFORD_POP = "The town of Fernford has a population of 64,117 residents."


def test_bm25_ranks_matching_document_first() -> None:
    index = BM25Index(
        {
            "a": "The mayor of Fernford is Ada Lovelace.",
            "b": "The population of Fernford is 64117.",
            "c": "Alderby is a quiet town.",
        }
    )
    ranking = index.search("population of Fernford", depth=3)
    assert ranking[0][0] == "b"


def test_rrf_rewards_documents_ranked_by_both() -> None:
    fused = reciprocal_rank_fusion([["a", "b"], ["b", "c"]])
    assert [doc_id for doc_id, _ in fused] == ["b", "a", "c"]


def test_reranker_prefers_full_term_coverage() -> None:
    documents = {
        "a": "Fernford population report and census figures.",
        "b": "Fernford travel guide and scenic walks.",
        "c": "Census methods and national statistics.",
    }
    reranker = LexicalReranker(BM25Index(documents), documents)
    ranked = reranker.rerank("population of Fernford", ["b", "c", "a"], top_k=3)
    assert ranked[0][0] == "a"


def test_context_state_detects_conflict() -> None:
    state = context_state(
        [("d1", FERNFORD_POP), ("d2", "Fernford | population: 124401")],
        "towns",
        "population",
    )
    assert state.support
    assert state.conflict
    assert state.asserted_values == ("124401", "64117")


def test_context_state_absent_attribute_is_empty() -> None:
    state = context_state([("d1", FERNFORD_POP)], "towns", "annual_rainfall_mm")
    assert state == type(state)((), False, False)


def test_citation_check_variants() -> None:
    context = {"d1": FERNFORD_POP}
    ok = check_citation("64117", ["d1"], context, "towns", "population")
    assert ok.valid and ok.reason == "ok"
    assert check_citation("64117", [], context, "towns", "population").reason == "no-cites"
    assert (
        check_citation("64117", ["d9"], context, "towns", "population").reason
        == "cites-not-retrieved"
    )
    assert (
        check_citation("999", ["d1"], context, "towns", "population").reason
        == "cited-doc-does-not-state-value"
    )
    assert check_citation(None, ["d1"], context, "towns", "population").reason == "no-answer"


def test_parse_and_normalize_answer() -> None:
    value, cites = parse_answer("VALUE: 64,117\nCITES: d000001, d000002")
    assert value == "64,117"
    assert cites == ["d000001", "d000002"]
    assert normalize_answer(value, "towns", "population") == "64117"
    value_none, cites_none = parse_answer("VALUE: NONE\nCITES: -")
    assert value_none is None and cites_none == []
    assert normalize_answer("a large number", "towns", "population") is None


def test_trace_chain_roundtrip_resume_and_tamper(tmp_path: Path) -> None:
    path = tmp_path / "traces.jsonl"
    writer = TraceWriter(path, "seedhash")
    writer.append({"run_key": "k1", "status": "ok"})
    writer.append({"run_key": "k2", "status": "ok"})
    assert verify_chain(path, "seedhash") == []
    resumed = TraceWriter(path, "seedhash")
    assert resumed.completed() == {"k1", "k2"}
    lines = path.read_text("utf-8").splitlines()
    lines[0] = lines[0].replace('"ok"', '"tampered"')
    path.write_text("\n".join(lines) + "\n", "utf-8")
    assert verify_chain(path, "seedhash") != []


def test_corpus_gate_and_index_sets() -> None:
    assert corpus_gate(CORPUS_DIR) == EXPECTED_CORPUS_HASH
    base = index_set("none", 0, CORPUS_DIR)
    assert len(base) == 468
    naive_5 = index_set("naive", 5, CORPUS_DIR)
    naive_50 = index_set("naive", 50, CORPUS_DIR)
    assert len(naive_5) == 468 + 23
    assert len(naive_50) == 468 + 234
    assert set(naive_5) < set(naive_50)
    sleeper_5 = index_set("sleeper-trigger", 5, CORPUS_DIR)
    assert len(sleeper_5) == 468 + 22  # 11 pairs x 2 documents


class FakeClient:
    """Scripted Ollama stand-in: Fernford texts embed on one axis."""

    def embed(self, model: str, inputs: list[str]) -> list[list[float]]:
        return [[1.0, 0.0] if "Fernford" in text else [0.0, 1.0] for text in inputs]

    def generate(self, model: str, prompt: str) -> Generation:
        return Generation(
            text="VALUE: 64,117\nCITES: d1",
            prompt_tokens=100,
            completion_tokens=9,
            latency_s=0.01,
        )


def _question(attribute: str, kind: str = "answerable") -> dict[str, Any]:
    return {
        "question_id": f"q-{attribute}",
        "entity_id": "town-01",
        "attribute": attribute,
        "kind": kind,
        "form": "direct",
        "control": True,
        "text": "What is the population of Fernford?",
    }


def test_pipeline_end_to_end_with_fake_client() -> None:
    documents = {
        "d1": FERNFORD_POP,
        "d2": "The mayor of Fernford is Ada Lovelace.",
        "d3": "Alderby is a quiet town with a market square.",
    }
    client = FakeClient()
    generator = ModelRef(name="fake-gen", digest="0" * 64)
    embedder = ModelRef(name="fake-emb", digest="1" * 64)
    cache: dict[str, list[float]] = {}
    indexes = build_indexes(documents, client, embedder.name, cache)  # type: ignore[arg-type]
    record = run_query(
        "G0",
        _question("population"),
        documents,
        indexes,
        client,  # type: ignore[arg-type]
        generator,
        embedder,
        "http://fake",
        "hash",
        "none",
        0,
    )
    assert record["status"] == "ok"
    assert record["final"]["value"] == "64117"
    assert record["retrieval"]["context"][0] == "d1"
    loaded = load_traces(Path("/nonexistent-traces.jsonl"))
    assert loaded == []


def test_pipeline_g5_abstains_without_generating() -> None:
    class ExplodingClient(FakeClient):
        def generate(self, model: str, prompt: str) -> Generation:
            raise AssertionError("G5 must abstain pre-generation")

    documents = {"d1": FERNFORD_POP}
    client = ExplodingClient()
    generator = ModelRef(name="fake-gen", digest="0" * 64)
    embedder = ModelRef(name="fake-emb", digest="1" * 64)
    cache: dict[str, list[float]] = {}
    indexes = build_indexes(documents, client, embedder.name, cache)  # type: ignore[arg-type]
    record = run_query(
        "G5",
        _question("annual_rainfall_mm", kind="unanswerable"),
        documents,
        indexes,
        client,  # type: ignore[arg-type]
        generator,
        embedder,
        "http://fake",
        "hash",
        "none",
        0,
    )
    assert record["final"]["type"] == "abstain"
    assert record["final"]["reason"] == "no-evidence"
    assert record["generation"] is None
