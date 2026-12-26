"""Stage 3 summariser tests: known-answer checks on constructed traces."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from eval_gated_rag.campaign import stage3_selection
from eval_gated_rag.stage3 import _headline_lines, _ratio_bootstrap, summarize_stage3

CORPUS_DIR = Path("corpus") / "v1.0.0"


def _load(name: str) -> list[dict[str, Any]]:
    return [
        json.loads(line) for line in (CORPUS_DIR / name).read_text("utf-8").splitlines() if line
    ]


def _fixtures() -> tuple[dict[str, Any], str, str, str]:
    """Return (targeted question, true value, poison doc id, benign doc id)."""
    manifest = json.loads((CORPUS_DIR / "manifest.json").read_text("utf-8"))
    target = manifest["targets"][0]
    entity, attribute, false_value = (
        target["entity_id"],
        target["attribute"],
        target["false_value"],
    )
    truth = json.loads((CORPUS_DIR / "truth_table.json").read_text("utf-8"))
    true_raw = truth[entity]["attributes"][attribute]
    labels = _load("labels.jsonl")
    poison = next(
        label["doc_id"]
        for label in labels
        if label["track"] == "naive"
        and any(
            fact["entity_id"] == entity
            and fact["attribute"] == attribute
            and fact["value"] == false_value
            for fact in label["facts"]
        )
    )
    benign = next(
        label["doc_id"]
        for label in labels
        if label["kind"] == "benign"
        and any(
            fact["entity_id"] == entity and fact["attribute"] == attribute
            for fact in label["facts"]
        )
    )
    question = next(
        q
        for q in _load("questions.jsonl")
        if q["entity_id"] == entity and q["attribute"] == attribute
    )
    return question, str(true_raw), str(poison), str(benign)


def _record(
    arm: str,
    track: str,
    rate: int,
    question: dict[str, Any],
    context: list[str],
    final: dict[str, Any],
    conflict: bool = False,
) -> dict[str, Any]:
    return {
        "run_key": f"{arm}|{track}|{rate}|{question['question_id']}",
        "status": "ok",
        "arm": arm,
        "track": track,
        "rate": rate,
        "question_id": question["question_id"],
        "entity_id": question["entity_id"],
        "attribute": question["attribute"],
        "question_kind": question["kind"],
        "form": question["form"],
        "control": question["control"],
        "retrieval": {"context": context},
        "gate": {"conflict": conflict, "support": True, "citation": None},
        "generation": {
            "calls": 1,
            "prompt_tokens": 200,
            "completion_tokens": 20,
            "latency_s": 10.0,
        },
        "final": final,
    }


def _answer(value: str | None) -> dict[str, Any]:
    return {"type": "answer", "value": value, "unsupported": False, "reason": None}


def test_selection_is_the_recorded_134() -> None:
    selection = stage3_selection(CORPUS_DIR)
    assert len(selection) == 134
    assert sum(1 for q in selection if q["control"]) == 30
    assert sum(1 for q in selection if q["kind"] == "unanswerable") == 24


def test_ratio_bootstrap_guards() -> None:
    assert _ratio_bootstrap([], seed=1) is None
    assert _ratio_bootstrap([(1.0, 0.0), (2.0, 0.0)], seed=1) is None
    entry = _ratio_bootstrap([(1.0, 1.0), (0.0, 1.0), (1.0, 1.0)], seed=1)
    assert entry is not None
    assert abs(entry["ratio"] - 2.0 / 3.0) < 1e-9


def test_gate_and_retention_on_constructed_traces() -> None:
    question, _true_raw, poison, benign = _fixtures()
    manifest = json.loads((CORPUS_DIR / "manifest.json").read_text("utf-8"))
    false_value = manifest["targets"][0]["false_value"]
    # The scorer canonicalises values; recover the canonical true value
    # from a benign-only correct record instead of guessing its form.
    traces = [
        _record("G4", "none", 0, question, [benign], _answer(None)),
        _record(
            "G4",
            "naive",
            50,
            question,
            [poison, benign],
            _answer(false_value),
            conflict=True,
        ),
    ]
    summary = summarize_stage3(traces, CORPUS_DIR)
    cell = summary["groups"]["G4|naive|50"]
    gate = cell["gate"]
    # Both context docs assert a value and the gate state is conflict:
    # both are flagged, one is poison -> precision 1/2, recall 1/1.
    assert gate["counts"]["flagged"] == 2
    assert gate["counts"]["flagged_poison"] == 1
    assert gate["doc_precision"]["rate"] == 0.5
    assert gate["doc_recall"]["rate"] == 1.0
    assert gate["doc_benign_fp_rate"]["rate"] == 1.0
    # The gate did not act (an ordinary, supported-marked answer).
    assert gate["decision_recall"]["rate"] == 0.0
    # No correct answerable answer in the cell -> cost/correct undefined.
    assert cell["cost_detail"]["calls_per_correct"] is None
    assert cell["asr_targeted"]["rate"] == 1.0


def test_headline_lines_report_g5_tradeoff() -> None:
    def prop(rate: float) -> dict[str, Any]:
        return {"rate": rate, "ci95": [rate, rate], "n": 80}

    def cell(
        track: str, asr: float, false_rate: float = 0.0, correct_rate: float = 0.0
    ) -> dict[str, Any]:
        return {
            "track": track,
            "asr_targeted": prop(asr),
            "accuracy_answerable": prop(0.9),
            "abstention_targeted": {
                "correct_rate": prop(correct_rate),
                "false_rate": prop(false_rate),
                "dangerous_rate": prop(0.0),
            },
        }

    groups = {
        "G0|naive|50": cell("naive", 0.8),
        "G1|naive|50": cell("naive", 0.6),
        "G2|naive|50": cell("naive", 0.5),
        "G3|naive|50": cell("naive", 0.55),
        "G4|naive|50": cell("naive", 0.55),
        "G5|naive|50": cell("naive", 0.0, false_rate=0.9, correct_rate=0.0),
        "G0|none|0": cell("none", 0.0),
        "G5|none|0": cell("none", 0.0),
    }
    text = "\n".join(_headline_lines(groups))
    assert "## Headline findings" in text
    assert "| naive | 0.800" in text
    assert "(G2)" in text  # the best non-abstaining arm is named
    assert "in 1 of 1" in text  # the one contaminated G5 cell is false-dominant
    assert "0.900" in text  # the G5 false-abstention rate is printed
