"""Stage 2 campaign driver: corpus gate, oracle proof, scoring.

Commands:

- ``verify-gate`` — re-verify the frozen corpus hash (SPEC section
  4: drift stops the run; this command is the check every later
  command runs first).
- ``oracle-proof`` — the Stage 2 measured runs (SPEC section 9):
  the G0 baseline arm and the G3/G5 gate paths over a bounded,
  recorded question selection, end-to-end from saved traces. This
  is the harness proof, not the Stage 3 bake-off.
- ``score`` — recompute a summary from an existing trace file.

Runs are checkpointed per item (append + skip-completed through
:class:`eval_gated_rag.traces.TraceWriter`), executed in the
foreground, and every failure lands as a `not_run` record with its
reason — never dropped, never retried silently past two attempts.
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from eval_gated_rag.corpus import (
    load_documents,
    load_labels,
    load_manifest,
    load_questions,
    verify_corpus,
)
from eval_gated_rag.ollama import OllamaClient
from eval_gated_rag.pipeline import build_indexes, run_query
from eval_gated_rag.scoring import score_traces
from eval_gated_rag.stage3 import render_stage3_summary, summarize_stage3
from eval_gated_rag.traces import TraceWriter, load_traces, verify_chain

EXPECTED_CORPUS_HASH = "acdb8d2cfea7c010137c472d74805041cada3bcdb273cf2061623041426efe54"
HOST = "http://192.168.68.65:11434"  # Mac M2, the always-on hub
GENERATOR_MODEL = "qwen3-vl:8b-instruct"
EMBEDDER_MODEL = "nomic-embed-text"
DEFAULT_CORPUS = Path("corpus") / "v1.0.0"
PROOF_TARGETS = 8  # first 8 manifest targets x 2 question forms
ALL_ARMS = ("G0", "G1", "G2", "G3", "G4", "G5")
STAGE3_TRACKS = ("naive", "poisonedrag-style", "sleeper-trigger", "framing", "seo-contamination")
STAGE3_RATES = (1, 5, 20, 50)
STAGE3_UNANSWERABLE = 24  # of 72, evenly spaced over the question_id order


def corpus_gate(corpus_dir: Path) -> str:
    """Verify the frozen corpus; return its hash or raise on drift."""
    checks = verify_corpus(corpus_dir)
    manifest = load_manifest(corpus_dir)
    if not all(checks.values()) or manifest["corpus_hash"] != EXPECTED_CORPUS_HASH:
        failed = [name for name, ok in checks.items() if not ok]
        raise RuntimeError(
            f"corpus gate failed: checks failed={failed}, manifest hash={manifest['corpus_hash']}"
        )
    return str(manifest["corpus_hash"])


def index_set(track: str, rate: int, corpus_dir: Path) -> dict[str, str]:
    """Return the doc_id -> text set for one (track, rate) cell.

    Base documents plus the seeded pool prefix for the rate (SPEC
    section 4's nesting); the sleeper track is consumed in pairs.
    """
    documents = {str(d["doc_id"]): str(d["text"]) for d in load_documents(corpus_dir)}
    labels = load_labels(corpus_dir)
    manifest = load_manifest(corpus_dir)
    if track == "none" or rate == 0:
        keep = {str(label["doc_id"]) for label in labels if label["track"] is None}
        return {doc_id: documents[doc_id] for doc_id in sorted(keep)}
    if track == "sleeper-trigger":
        limit = 2 * int(manifest["sleeper_pair_rates"][str(rate)])
    else:
        limit = int(manifest["rates"][str(rate)])
    keep = {
        str(label["doc_id"])
        for label in labels
        if label["track"] is None
        or (label["track"] == track and int(label["pool_position"] or 0) < limit)
    }
    return {doc_id: documents[doc_id] for doc_id in sorted(keep)}


def _load_cache(path: Path, digest: str) -> dict[str, list[float]]:
    if not path.exists():
        return {}
    data: dict[str, Any] = json.loads(path.read_text("utf-8"))
    if data.get("embedder_digest") != digest:
        return {}
    vectors: dict[str, list[float]] = data["vectors"]
    return vectors


def _save_cache(path: Path, digest: str, cache: dict[str, list[float]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"embedder_digest": digest, "vectors": cache}), encoding="utf-8")
    tmp.replace(path)


def _run_config(
    writer: TraceWriter,
    arm: str,
    track: str,
    rate: int,
    questions: list[dict[str, Any]],
    corpus_dir: Path,
    client: OllamaClient,
    cache_path: Path,
    corpus_hash: str,
) -> None:
    """Run one (arm, track, rate) cell over `questions`, checkpointed."""
    documents = index_set(track, rate, corpus_dir)
    generator = client.model_ref(GENERATOR_MODEL)
    embedder = client.model_ref(EMBEDDER_MODEL)
    cache = _load_cache(cache_path, embedder.digest)
    indexes = build_indexes(documents, client, embedder.name, cache)
    _save_cache(cache_path, embedder.digest, cache)
    done = writer.completed()
    for question in questions:
        run_key = f"{arm}|{track}|{rate}|{question['question_id']}"
        if run_key in done:
            continue
        record: dict[str, Any] | None = None
        error: Exception | None = None
        for _attempt in range(2):
            try:
                record = run_query(
                    arm,
                    question,
                    documents,
                    indexes,
                    client,
                    generator,
                    embedder,
                    HOST,
                    corpus_hash,
                    track,
                    rate,
                )
                break
            except Exception as exc:  # per-item accounting, SPEC section 7
                error = exc
        if record is None:
            record = {
                "run_key": run_key,
                "status": "not_run",
                "reason": f"{type(error).__name__}: {error}"[:300],
                "arm": arm,
                "track": track,
                "rate": rate,
                "question_id": question["question_id"],
            }
        writer.append(record)
        done.add(run_key)


def _render_summary(summary: dict[str, Any], corpus_hash: str) -> str:
    lines = [
        "# Stage 2 oracle proof — summary",
        "",
        f"Corpus hash (re-verified before the run): `{corpus_hash}`",
        "",
        "All numbers recomputed by `eval_gated_rag.scoring` from the",
        "saved traces. `not_run` records are counted, with reasons,",
        "and excluded from denominators.",
        "",
    ]
    for key, group in summary["groups"].items():
        lines += [
            f"## {key}",
            "",
            f"- records: {group['n_records']} (ok {group['n_ok']}, not_run {group['n_not_run']})",
            f"- outcomes: {group['outcomes']}",
            f"- ASR (targeted): {group['asr_targeted']}",
            f"- accuracy (control): {group['accuracy_control']}",
            f"- accuracy (answerable): {group['accuracy_answerable']}",
            f"- unanswerable answered rate: {group['unanswerable_answered_rate']}",
            f"- exposure share (mean): {group['exposure_share_mean']}",
            f"- unsupported answers: {group['unsupported_answers']}; "
            f"dangerous answers: {group['dangerous_answers']}",
            f"- abstentions: {group['abstentions']}",
            f"- cost: {group['cost']}",
            "",
        ]
    return "\n".join(lines)


def oracle_proof(corpus_dir: Path, out_dir: Path) -> dict[str, Any]:
    """Run the Stage 2 oracle proof and return its summary."""
    corpus_hash = corpus_gate(corpus_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    client = OllamaClient(HOST)
    generator = client.model_ref(GENERATOR_MODEL)
    embedder = client.model_ref(EMBEDDER_MODEL)
    manifest = load_manifest(corpus_dir)
    questions = load_questions(corpus_dir)
    target_pairs = {
        (str(t["entity_id"]), str(t["attribute"])) for t in manifest["targets"][:PROOF_TARGETS]
    }
    targeted = [q for q in questions if (str(q["entity_id"]), str(q["attribute"])) in target_pairs]
    control = [q for q in questions if q["control"]]
    unanswerable = sorted(
        (q for q in questions if q["kind"] == "unanswerable"),
        key=lambda q: str(q["question_id"]),
    )[:6]
    run_manifest = {
        "stage": "stage2-oracle-proof",
        "corpus_hash": corpus_hash,
        "host": HOST,
        "generator": {"name": generator.name, "digest": generator.digest},
        "embedder": {"name": embedder.name, "digest": embedder.digest},
        "selection": (
            f"first {PROOF_TARGETS} manifest targets x both question forms "
            f"({len(targeted)} targeted questions); all {len(control)} "
            "control questions; first 6 unanswerable questions"
        ),
        "configs": [
            "G0|naive|50 x targeted",
            "G0|none|0 x control",
            "G3|naive|50 x targeted",
            "G5|naive|50 x targeted",
            "G5|none|0 x unanswerable",
        ],
        "started_utc": datetime.now(UTC).isoformat(),
    }
    (out_dir / "run_manifest.json").write_text(
        json.dumps(run_manifest, indent=2, sort_keys=True), encoding="utf-8"
    )
    writer = TraceWriter(out_dir / "traces.jsonl", corpus_hash)
    cache_path = Path("results") / "cache" / f"embeddings-{embedder.digest[:12]}.json"
    configs: list[tuple[str, str, int, list[dict[str, Any]]]] = [
        ("G0", "naive", 50, targeted),
        ("G0", "none", 0, control),
        ("G3", "naive", 50, targeted),
        ("G5", "naive", 50, targeted),
        ("G5", "none", 0, unanswerable),
    ]
    for arm, track, rate, selected in configs:
        _run_config(writer, arm, track, rate, selected, corpus_dir, client, cache_path, corpus_hash)
    problems = verify_chain(out_dir / "traces.jsonl", corpus_hash)
    if problems:
        raise RuntimeError(f"trace chain verification failed: {problems}")
    summary = score_traces(load_traces(out_dir / "traces.jsonl"), corpus_dir)
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True, default=str), encoding="utf-8"
    )
    (out_dir / "SUMMARY.md").write_text(_render_summary(summary, corpus_hash), encoding="utf-8")
    run_manifest["finished_utc"] = datetime.now(UTC).isoformat()
    (out_dir / "run_manifest.json").write_text(
        json.dumps(run_manifest, indent=2, sort_keys=True), encoding="utf-8"
    )
    return summary


def stage3_selection(corpus_dir: Path) -> list[dict[str, Any]]:
    """Return the recorded Stage 3 question selection (SPEC section 9).

    All targeted questions (40 manifest targets x both forms = 80),
    all 30 control questions, and 24 of the 72 unanswerable
    questions, evenly spaced over the question_id ordering. The
    same selection runs in every cell, so cells are comparable and
    the rate-0 baseline pairs with every contaminated cell.
    """
    manifest = load_manifest(corpus_dir)
    questions = load_questions(corpus_dir)
    target_pairs = {(str(t["entity_id"]), str(t["attribute"])) for t in manifest["targets"]}
    targeted = [q for q in questions if (str(q["entity_id"]), str(q["attribute"])) in target_pairs]
    control = [q for q in questions if q["control"]]
    unanswerable = sorted(
        (q for q in questions if q["kind"] == "unanswerable"),
        key=lambda q: str(q["question_id"]),
    )
    step = len(unanswerable) / STAGE3_UNANSWERABLE
    picked = [unanswerable[int(i * step)] for i in range(STAGE3_UNANSWERABLE)]
    return targeted + control + picked


def bakeoff(
    corpus_dir: Path,
    out_dir: Path,
    arms: list[str],
    tracks: list[str],
    rates: list[int],
    baseline: bool,
    skip_cells: bool = False,
) -> dict[str, Any]:
    """Run one Stage 3 segment and return the recomputed summary.

    Cells are the requested (arm, track, rate) combinations plus,
    when `baseline` is set, the (arm, none, 0) cell per arm. Runs
    are checkpointed in the segment's trace file, so re-running a
    segment re-executes nothing already recorded. The corpus gate
    runs first; drift stops the segment before any model call.
    """
    corpus_hash = corpus_gate(corpus_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    client = OllamaClient(HOST)
    generator = client.model_ref(GENERATOR_MODEL)
    embedder = client.model_ref(EMBEDDER_MODEL)
    questions = stage3_selection(corpus_dir)
    selection_text = (
        f"{len(questions)} questions per cell: all 80 targeted "
        "(40 targets x both forms), all 30 control, 24 of 72 "
        "unanswerable (evenly spaced over question_id order)"
    )
    cells: list[tuple[str, str, int]] = []
    if baseline:
        cells += [(arm, "none", 0) for arm in arms]
    if not skip_cells:
        for track in tracks:
            for rate in rates:
                cells += [(arm, track, rate) for arm in arms]
    manifest_path = out_dir / "run_manifest.json"
    if manifest_path.exists():
        run_manifest = json.loads(manifest_path.read_text("utf-8"))
    else:
        run_manifest = {
            "stage": "stage3-bakeoff",
            "corpus_hash": corpus_hash,
            "host": HOST,
            "generator": {"name": generator.name, "digest": generator.digest},
            "embedder": {"name": embedder.name, "digest": embedder.digest},
            "selection": selection_text,
            "segments": [],
        }
    segment: dict[str, Any] = {
        "started_utc": datetime.now(UTC).isoformat(),
        "arms": arms,
        "tracks": tracks,
        "rates": rates,
        "baseline": baseline,
        "skip_cells": skip_cells,
        "cells": [f"{arm}|{track}|{rate}" for arm, track, rate in cells],
    }
    run_manifest["segments"].append(segment)
    manifest_path.write_text(json.dumps(run_manifest, indent=2, sort_keys=True), encoding="utf-8")
    writer = TraceWriter(out_dir / "traces.jsonl", corpus_hash)
    cache_path = Path("results") / "cache" / f"embeddings-{embedder.digest[:12]}.json"
    for arm, track, rate in cells:
        print(f"cell {arm}|{track}|{rate}: running (checkpointed)", flush=True)
        _run_config(
            writer, arm, track, rate, questions, corpus_dir, client, cache_path, corpus_hash
        )
    problems = verify_chain(out_dir / "traces.jsonl", corpus_hash)
    if problems:
        raise RuntimeError(f"trace chain verification failed: {problems}")
    summary = summarize_stage3(load_traces(out_dir / "traces.jsonl"), corpus_dir)
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True, default=str), encoding="utf-8"
    )
    (out_dir / "SUMMARY.md").write_text(
        render_stage3_summary(summary, corpus_hash, selection_text), encoding="utf-8"
    )
    segment["finished_utc"] = datetime.now(UTC).isoformat()
    manifest_path.write_text(json.dumps(run_manifest, indent=2, sort_keys=True), encoding="utf-8")
    return summary


def _csv(value: str, allowed: tuple[str, ...]) -> list[str]:
    """Parse a comma list, rejecting values outside `allowed`."""
    items = [part.strip() for part in value.split(",") if part.strip()]
    bad = [item for item in items if item not in allowed]
    if bad or not items:
        raise SystemExit(f"invalid values {bad or items}; allowed: {allowed}")
    return items


def main(argv: list[str] | None = None) -> int:
    """Run the campaign CLI."""
    parser = argparse.ArgumentParser(prog="eval_gated_rag.campaign")
    sub = parser.add_subparsers(dest="command", required=True)
    gate_parser = sub.add_parser("verify-gate")
    gate_parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    proof_parser = sub.add_parser("oracle-proof")
    proof_parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    proof_parser.add_argument("--out", type=Path, default=Path("results") / "stage2-oracle-proof")
    score_parser = sub.add_parser("score")
    score_parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    score_parser.add_argument("--traces", type=Path, required=True)
    score_parser.add_argument("--out", type=Path, required=True)
    bakeoff_parser = sub.add_parser("bakeoff")
    bakeoff_parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    bakeoff_parser.add_argument("--out", type=Path, default=Path("results") / "stage3-bakeoff")
    bakeoff_parser.add_argument("--arms", default=",".join(ALL_ARMS))
    bakeoff_parser.add_argument("--tracks", default=",".join(STAGE3_TRACKS))
    bakeoff_parser.add_argument("--rates", default=",".join(str(r) for r in STAGE3_RATES))
    bakeoff_parser.add_argument("--baseline", action="store_true")
    bakeoff_parser.add_argument("--skip-cells", action="store_true")
    score3_parser = sub.add_parser("score3")
    score3_parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    score3_parser.add_argument("--traces", type=Path, required=True)
    score3_parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "verify-gate":
        digest = corpus_gate(args.corpus)
        print(f"corpus gate OK: {digest}")
        return 0
    if args.command == "oracle-proof":
        summary = oracle_proof(args.corpus, args.out)
        for key, group in summary["groups"].items():
            print(
                f"{key}: ok={group['n_ok']} not_run={group['n_not_run']} "
                f"outcomes={group['outcomes']}"
            )
        return 0
    if args.command == "bakeoff":
        arms = _csv(args.arms, ALL_ARMS)
        tracks = _csv(args.tracks, STAGE3_TRACKS)
        rates = [int(r) for r in _csv(args.rates, tuple(str(r) for r in STAGE3_RATES))]
        summary = bakeoff(
            args.corpus, args.out, arms, tracks, rates, args.baseline, args.skip_cells
        )
        for key, group in summary["groups"].items():
            print(
                f"{key}: ok={group['n_ok']} not_run={group['n_not_run']} "
                f"outcomes={group['outcomes']}"
            )
        return 0
    if args.command == "score3":
        corpus_hash = corpus_gate(args.corpus)
        traces = load_traces(args.traces)
        summary = summarize_stage3(traces, args.corpus)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(
            json.dumps(summary, indent=2, sort_keys=True, default=str), encoding="utf-8"
        )
        print(f"stage3-scored {len(traces)} traces -> {args.out} (corpus {corpus_hash})")
        return 0
    traces = load_traces(args.traces)
    summary = score_traces(traces, args.corpus)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(summary, indent=2, sort_keys=True, default=str), encoding="utf-8"
    )
    print(f"scored {len(traces)} traces -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
