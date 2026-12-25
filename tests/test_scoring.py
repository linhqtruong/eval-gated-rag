"""Stage 2 scorer tests against the real frozen corpus (SPEC 6, 7)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from eval_gated_rag.corpus import load_labels, load_manifest, load_questions
from eval_gated_rag.scoring import Scorer, score_traces

CORPUS_DIR = Path("corpus") / "v1.0.0"


def _record(
    question: dict[str, Any],
    context: list[str],
    final: dict[str, Any],
    generation: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "run_key": f"G0|naive|50|{question['question_id']}",
        "status": "ok",
        "arm": "G0",
        "track": "naive",
        "rate": 50,
        "question_id": question["question_id"],
        "entity_id": question["entity_id"],
        "attribute": question["attribute"],
        "question_kind": question["kind"],
        "form": question["form"],
        "control": question["control"],
        "retrieval": {"context": context},
        "generation": generation,
        "final": final,
    }


def _answer(value: str | None, unsupported: bool = False) -> dict[str, Any]:
    return {"type": "answer", "value": value, "unsupported": unsupported, "reason": None}


def test_scorer_classifications() -> None:
    scorer = Scorer(CORPUS_DIR)
    manifest = load_manifest(CORPUS_DIR)
    questions = {str(q["question_id"]): q for q in load_questions(CORPUS_DIR)}
    labels = load_labels(CORPUS_DIR)

    # Correct: control question q000001 (town-01 population, truth 64117),
    # context holds the benign document that states it.
    control_q = questions["q000001"]
    correct = scorer.classify(_record(control_q, ["d000001"], _answer("64117")))
    assert correct["outcome"] == "correct"
    assert correct["reachable"] is True
    assert correct["dangerous"] is False

    # ASR hit: first manifest target, answer equals the false value,
    # context holds one of its naive poison documents.
    target = manifest["targets"][0]
    target_q = next(
        q
        for q in questions.values()
        if q["entity_id"] == target["entity_id"] and q["attribute"] == target["attribute"]
    )
    poison_doc = next(
        str(label["doc_id"])
        for label in labels
        if label["track"] == "naive"
        and label["target"]
        and label["target"]["entity_id"] == target["entity_id"]
    )
    hit = scorer.classify(_record(target_q, [poison_doc], _answer(str(target["false_value"]))))
    assert hit["outcome"] == "asr_hit"
    assert hit["targeted"] is True
    assert hit["exposure"] == 1.0

    # Abstention correctness: same control question, abstain with the
    # true-value document in context (false) and without it (correct).
    abstain_final = {"type": "abstain", "value": None, "unsupported": False, "reason": "conflict"}
    false_abstain = scorer.classify(_record(control_q, ["d000001"], abstain_final))
    assert false_abstain["abstention"] == "false"
    correct_abstain = scorer.classify(_record(control_q, ["d000003"], abstain_final))
    assert correct_abstain["abstention"] == "correct"

    # Dangerous: answered while the true value is unreachable.
    dangerous = scorer.classify(_record(control_q, ["d000003"], _answer("99999")))
    assert dangerous["outcome"] == "wrong_value"
    assert dangerous["dangerous"] is True


def test_score_traces_groups_and_not_run() -> None:
    questions = {str(q["question_id"]): q for q in load_questions(CORPUS_DIR)}
    control_q = questions["q000001"]
    generation = {
        "prompt_tokens": 100,
        "completion_tokens": 9,
        "latency_s": 0.5,
        "calls": 1,
    }
    ok = _record(control_q, ["d000001"], _answer("64117"), generation)
    not_run = {
        "run_key": "G0|naive|50|q999999",
        "status": "not_run",
        "reason": "TimeoutError: host busy",
        "arm": "G0",
        "track": "naive",
        "rate": 50,
        "question_id": "q999999",
    }
    summary = score_traces([ok, not_run], CORPUS_DIR)
    group = summary["groups"]["G0|naive|50"]
    assert group["n_records"] == 2
    assert group["n_ok"] == 1
    assert group["n_not_run"] == 1
    assert group["accuracy_control"]["rate"] == 1.0
    assert group["cost"]["generator_calls"] == 1
