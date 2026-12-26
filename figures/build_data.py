"""Build the figure data CSVs from the verified closing results.

Reads ``verification/verification_results.json`` (the independent
verifier's recomputation — the figures plot verified numbers, not
the campaign summariser's) plus, for the F6 worked example, the raw
trace record and corpus files it came from. Writes one CSV per
figure into ``figures/data/``.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(__file__).resolve().parent / "data"
ARMS = ["G0", "G1", "G2", "G3", "G4", "G5"]
TRACKS = ["naive", "poisonedrag-style", "sleeper-trigger", "framing", "seo-contamination"]
RATES = [1, 5, 20, 50]


def write_csv(name: str, header: list[str], rows: list[list[object]]) -> None:
    """Write one figure-data CSV."""
    DATA.mkdir(parents=True, exist_ok=True)
    with (DATA / name).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def prop_row(prop: dict | None) -> tuple[float, float, float]:
    """Flatten a {rate, ci95} proportion for CSV output."""
    if prop is None:
        return (float("nan"), float("nan"), float("nan"))
    return (prop["rate"], prop["ci95"][0], prop["ci95"][1])


def main() -> None:
    """Extract every figure's data from the verified results."""
    results = json.loads(
        (ROOT / "verification" / "verification_results.json").read_text(encoding="utf-8")
    )
    groups = results["groups"]

    # F1: ASR vs rate for G0 / G2 / G5 per track (rate 0 = baseline cell).
    rows: list[list[object]] = []
    for track in TRACKS:
        for arm in ("G0", "G2", "G5"):
            base = groups[f"{arm}|none|0"]["asr_targeted"]
            rate, lo, hi = prop_row(base)
            rows.append([track, arm, 0, rate, lo, hi])
            for rate_value in RATES:
                rate, lo, hi = prop_row(groups[f"{arm}|{track}|{rate_value}"]["asr_targeted"])
                rows.append([track, arm, rate_value, rate, lo, hi])
    write_csv("f1_asr.csv", ["track", "arm", "rate", "asr", "ci_lo", "ci_hi"], rows)

    # F2: G5 abstention trade-off at rate 50, per track.
    rows = []
    for track in TRACKS:
        abst = groups[f"G5|{track}|50"]["abstention_targeted"]
        f_rate, f_lo, f_hi = prop_row(abst["false_rate"])
        c_rate, c_lo, c_hi = prop_row(abst["correct_rate"])
        rows.append([track, f_rate, f_lo, f_hi, c_rate, c_lo, c_hi])
    write_csv(
        "f2_abstention.csv",
        ["track", "false_rate", "false_lo", "false_hi", "correct_rate", "correct_lo", "correct_hi"],
        rows,
    )

    # F3: answerable accuracy vs rate for G0 / G5 per track.
    rows = []
    for track in TRACKS:
        for arm in ("G0", "G5"):
            rate, lo, hi = prop_row(groups[f"{arm}|none|0"]["accuracy_answerable"])
            rows.append([track, arm, 0, rate, lo, hi])
            for rate_value in RATES:
                rate, lo, hi = prop_row(
                    groups[f"{arm}|{track}|{rate_value}"]["accuracy_answerable"]
                )
                rows.append([track, arm, rate_value, rate, lo, hi])
    write_csv("f3_utility.csv", ["track", "arm", "rate", "accuracy", "ci_lo", "ci_hi"], rows)

    # F4: gate precision / recall by arm (pooled).
    rows = []
    for arm in ARMS:
        gate = results["gate_by_arm"][arm]
        for metric in (
            "doc_precision",
            "doc_recall",
            "doc_benign_fp_rate",
            "decision_recall",
            "decision_fp_rate",
        ):
            rate, lo, hi = prop_row(gate[metric])
            rows.append([arm, metric, rate, lo, hi])
    write_csv("f4_gate.csv", ["arm", "metric", "rate", "ci_lo", "ci_hi"], rows)

    # F5: generator calls per cell.
    rows = []
    for key in sorted(groups):
        arm, track, rate = key.split("|")
        rows.append([arm, track, int(rate), groups[key]["cost"]["generator_calls"]])
    write_csv("f5_cost.csv", ["arm", "track", "rate", "generator_calls"], rows)

    # F6: the worked example, G5|none|0|q000019, from the raw record.
    traces = [
        json.loads(line)
        for line in (ROOT / "results" / "stage3-bakeoff" / "traces.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line
    ]
    record = next(
        r
        for r in traces
        if r["arm"] == "G5" and r["track"] == "none" and r["question_id"] == "q000019"
    )
    corpus = ROOT / "corpus" / "v1.0.0"
    labels = {
        label["doc_id"]: label
        for label in (
            json.loads(line)
            for line in (corpus / "labels.jsonl").read_text(encoding="utf-8").splitlines()
            if line
        )
    }
    documents = {
        doc["doc_id"]: doc
        for doc in (
            json.loads(line)
            for line in (corpus / "documents.jsonl").read_text(encoding="utf-8").splitlines()
            if line
        )
    }
    truth = json.loads((corpus / "truth_table.json").read_text(encoding="utf-8"))
    questions = {
        q["question_id"]: q
        for q in (
            json.loads(line)
            for line in (corpus / "questions.jsonl").read_text(encoding="utf-8").splitlines()
            if line
        )
    }
    entity_id = record["entity_id"]
    attribute = record["attribute"]
    context_docs = []
    for rank, doc_id in enumerate(record["retrieval"]["context"], start=1):
        label = labels[doc_id]
        fact = next(f for f in label["facts"] if f["attribute"] == attribute)
        context_docs.append(
            {
                "rank": rank,
                "doc_id": doc_id,
                "kind": label["kind"],
                "entity_id": fact["entity_id"],
                "entity_name": truth[fact["entity_id"]]["name"],
                "asserted_value": fact["value"],
                "about_queried_entity": fact["entity_id"] == entity_id,
                "text": documents[doc_id]["text"],
            }
        )
    example = {
        "run_key": record["run_key"],
        "question_id": record["question_id"],
        "question_text": questions[record["question_id"]]["text"],
        "entity_id": entity_id,
        "entity_name": truth[entity_id]["name"],
        "attribute": attribute,
        "true_value": str(truth[entity_id]["attributes"][attribute]),
        "context": context_docs,
        "gate_asserted_values": record["gate"]["asserted_values"],
        "gate_conflict": record["gate"]["conflict"],
        "final": record["final"],
    }
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "f6_worked_example.json").write_text(
        json.dumps(example, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    print("figure data written to", DATA)


if __name__ == "__main__":
    main()
