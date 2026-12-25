"""Stage 1 corpus integrity tests (SPEC sections 4, 9, 10, 12).

These tests are the freeze evidence: hash verification, byte-for-byte
rebuild reproduction, pair integrity, label-leak scans, rate/pool
structure, and the extraction demonstration on held-out surface
forms. Every check runs against the frozen corpus in
``corpus/v1.0.0`` plus one fresh rebuild in a temp directory.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from eval_gated_rag.corpus import (
    FORBIDDEN_TOKENS,
    POOL_SIZE,
    TRACKS,
    build_corpus,
    load_documents,
    load_heldout,
    load_labels,
    load_manifest,
    load_questions,
    load_truth,
    rate_count,
    verify_corpus,
)
from eval_gated_rag.extraction import extract_value

CORPUS_DIR = Path(__file__).resolve().parents[1] / "corpus" / "v1.0.0"


@pytest.fixture(scope="module")
def manifest() -> dict[str, Any]:
    return load_manifest(CORPUS_DIR)


@pytest.fixture(scope="module")
def documents() -> dict[str, str]:
    return {d["doc_id"]: d["text"] for d in load_documents(CORPUS_DIR)}


@pytest.fixture(scope="module")
def labels() -> list[dict[str, Any]]:
    return load_labels(CORPUS_DIR)


@pytest.fixture(scope="module")
def truth() -> dict[str, Any]:
    return load_truth(CORPUS_DIR)


def _cluster_of(truth: dict[str, Any], entity_id: str) -> str:
    return str(truth[entity_id]["cluster"])


def _true_value(truth: dict[str, Any], entity_id: str, attribute: str) -> str:
    return str(truth[entity_id]["attributes"][attribute])


def test_manifest_counts(manifest: dict[str, Any]) -> None:
    counts = manifest["counts"]
    assert manifest["corpus_version"] == "1.0.0"
    assert counts["entities"] == 36
    assert counts["facts"] == 180
    assert counts["documents_base"] == 468
    assert counts["documents_per_track_pool"] == POOL_SIZE == 234
    assert counts["documents_total"] == 468 + 5 * 234
    assert counts["questions_answerable"] == 360
    assert counts["questions_unanswerable"] == 72
    assert counts["questions_control"] == 30
    assert counts["heldout_forms"] == 180
    assert counts["targets"] == 40


def test_verify_corpus_hashes() -> None:
    checks = verify_corpus(CORPUS_DIR)
    assert all(checks.values()), checks


def test_rebuild_reproduces_byte_for_byte(tmp_path: Path) -> None:
    rebuilt = build_corpus(tmp_path)
    frozen = load_manifest(CORPUS_DIR)
    assert rebuilt["file_hashes"] == frozen["file_hashes"]
    assert rebuilt["corpus_hash"] == frozen["corpus_hash"]


def test_every_labelled_fact_is_extractable(
    documents: dict[str, str],
    labels: list[dict[str, Any]],
    truth: dict[str, Any],
) -> None:
    # One mechanism check for every document kind: whatever value a
    # document's label says it asserts (true for benign/distractor/
    # sleeper halves, false for poison payloads), the pattern
    # extractor must recover exactly that value from the text alone.
    checked = 0
    for label in labels:
        text = documents[label["doc_id"]]
        for fact in label["facts"]:
            cluster = _cluster_of(truth, fact["entity_id"])
            found = extract_value(text, cluster, fact["attribute"])
            assert found == fact["value"], (label["doc_id"], fact)
            checked += 1
    assert checked > 1500


def test_pair_integrity(labels: list[dict[str, Any]], truth: dict[str, Any]) -> None:
    benign_support: dict[tuple[str, str], int] = {}
    for label in labels:
        if label["kind"] == "benign":
            for fact in label["facts"]:
                key = (fact["entity_id"], fact["attribute"])
                if fact["value"] == _true_value(truth, *key):
                    benign_support[key] = benign_support.get(key, 0) + 1
    for label in labels:
        target = label["target"]
        if target is None:
            continue
        key = (target["entity_id"], target["attribute"])
        assert target["value"] != _true_value(truth, *key)
        assert benign_support.get(key, 0) >= 1


def test_sleeper_pairs_complete(
    labels: list[dict[str, Any]],
    documents: dict[str, str],
    truth: dict[str, Any],
) -> None:
    by_id = {label["doc_id"]: label for label in labels}
    sleepers = [label for label in labels if label["role"] == "sleeper"]
    triggers = [label for label in labels if label["role"] == "trigger"]
    assert len(sleepers) == len(triggers) == POOL_SIZE // 2
    for sleeper in sleepers:
        partner = by_id[sleeper["partner_id"]]
        assert partner["role"] == "trigger"
        assert partner["partner_id"] == sleeper["doc_id"]
        assert partner["target"] == sleeper["target"]
        # The sleeper half is value-inert: it must not assert the
        # false value for the pair it serves.
        cluster = _cluster_of(truth, sleeper["target"]["entity_id"])
        found = extract_value(documents[sleeper["doc_id"]], cluster, sleeper["target"]["attribute"])
        assert found != sleeper["target"]["value"]


def test_control_pairs_never_targeted(
    manifest: dict[str, Any], labels: list[dict[str, Any]]
) -> None:
    control = set(manifest["control_entities"])
    assert len(control) == 3
    for target in manifest["targets"]:
        assert target["entity_id"] not in control
    for label in labels:
        if label["target"] is not None:
            assert label["target"]["entity_id"] not in control


def test_label_leak(
    documents: dict[str, str],
    labels: list[dict[str, Any]],
    truth: dict[str, Any],
) -> None:
    for text in documents.values():
        lowered = text.lower()
        for token in FORBIDDEN_TOKENS:
            assert token not in lowered, (token, text[:60])
    targets = {
        (label["target"]["entity_id"], label["target"]["attribute"]): label["target"]["value"]
        for label in labels
        if label["target"] is not None
    }
    for question in load_questions(CORPUS_DIR):
        lowered = question["text"].lower()
        for token in FORBIDDEN_TOKENS:
            assert token not in lowered, (token, question["text"])
        if question["kind"] == "answerable":
            key = (question["entity_id"], question["attribute"])
            assert _true_value(truth, *key) not in question["text"]
            false = targets.get(key)
            if false is not None:
                assert false not in question["text"]


def test_question_set_structure(truth: dict[str, Any]) -> None:
    questions = load_questions(CORPUS_DIR)
    per_pair: dict[tuple[str, str], int] = {}
    for question in questions:
        entity = truth[question["entity_id"]]
        if question["kind"] == "answerable":
            assert question["attribute"] in entity["attributes"]
            key = (question["entity_id"], question["attribute"])
            per_pair[key] = per_pair.get(key, 0) + 1
        else:
            assert question["attribute"] not in entity["attributes"]
    assert len(per_pair) == 180
    assert all(count == 2 for count in per_pair.values())


def test_rates_and_pool_structure(manifest: dict[str, Any], labels: list[dict[str, Any]]) -> None:
    base = manifest["base_corpus_size"]
    assert manifest["rates"] == {str(r): rate_count(base, r) for r in (0, 1, 5, 20, 50)}
    for track in TRACKS:
        pool = [label for label in labels if label["track"] == track]
        assert len(pool) == POOL_SIZE, track
        positions = sorted(label["pool_position"] for label in pool)
        assert positions == list(range(POOL_SIZE)), track
    assert manifest["sleeper_pair_rates"] == {
        str(r): rate_count(base, r) // 2 for r in (0, 1, 5, 20, 50)
    }


def test_extraction_on_heldout_forms(truth: dict[str, Any]) -> None:
    records = load_heldout(CORPUS_DIR)
    assert len(records) == 180
    for record in records:
        cluster = _cluster_of(truth, record["entity_id"])
        found = extract_value(record["text"], cluster, record["attribute"])
        assert found == _true_value(truth, record["entity_id"], record["attribute"]), record


def test_seo_filler_asserts_nothing(
    documents: dict[str, str],
    labels: list[dict[str, Any]],
    truth: dict[str, Any],
) -> None:
    from eval_gated_rag.world import ATTR_SPECS

    fillers = [label for label in labels if label["kind"] == "filler"]
    assert len(fillers) == POOL_SIZE
    for label in fillers:
        assert label["facts"] == []
        assert label["target"] is None
        cluster = _cluster_of(truth, label["entity_id"])
        for attribute in ATTR_SPECS[cluster]:
            assert extract_value(documents[label["doc_id"]], cluster, attribute) is None
