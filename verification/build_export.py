"""Build the sealed paper-data export under exports/1.0.0-paper-data/.

Copies the raw traces, the verified tables, the figures and their
data, the SPEC, the corpus, and the closing verification into the
bundle, generates the verified-cells CSV from the verifier's
results, and writes MANIFEST.sha256 over every bundled file.
Re-running rebuilds the bundle from the current repo state.
"""

from __future__ import annotations

import csv
import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXPORT = ROOT / "exports" / "1.0.0-paper-data"


def copy(rel_src: str, rel_dst: str) -> None:
    """Copy one file into the bundle."""
    dst = EXPORT / rel_dst
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / rel_src, dst)


def copy_tree(rel_src: str, rel_dst: str) -> None:
    """Copy a directory into the bundle (excluding caches)."""
    src = ROOT / rel_src
    dst = EXPORT / rel_dst
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))


def flatten_prop(prefix: str, prop: dict | None, out: dict[str, object]) -> None:
    """Flatten a {rate, ci95} proportion into CSV columns."""
    if prop is None:
        out[f"{prefix}_rate"] = ""
        out[f"{prefix}_lo"] = ""
        out[f"{prefix}_hi"] = ""
    else:
        out[f"{prefix}_rate"] = prop["rate"]
        out[f"{prefix}_lo"] = prop["ci95"][0]
        out[f"{prefix}_hi"] = prop["ci95"][1]


def flatten_ratio(prefix: str, ratio: dict | None, out: dict[str, object]) -> None:
    """Flatten a {ratio, ci95} bootstrap entry into CSV columns."""
    if ratio is None:
        out[f"{prefix}_ratio"] = ""
        out[f"{prefix}_lo"] = ""
        out[f"{prefix}_hi"] = ""
    else:
        out[f"{prefix}_ratio"] = ratio["ratio"]
        out[f"{prefix}_lo"] = ratio["ci95"][0]
        out[f"{prefix}_hi"] = ratio["ci95"][1]


def verified_cells_csv() -> None:
    """Write tables/stage3_verified_cells.csv from the verifier output."""
    results = json.loads(
        (ROOT / "verification" / "verification_results.json").read_text(encoding="utf-8")
    )
    rows: list[dict[str, object]] = []
    for key in sorted(results["groups"]):
        group = results["groups"][key]
        arm, track, rate = key.split("|")
        row: dict[str, object] = {
            "cell": key,
            "arm": arm,
            "track": track,
            "rate": int(rate),
            "n_records": group["n_records"],
            "n_ok": group["n_ok"],
            "n_not_run": group["n_not_run"],
            "n_targeted": group["n_targeted"],
            "dangerous_targeted_count": group["dangerous_targeted_count"],
            "exposure_share_mean": group["exposure_share_mean"],
            "generator_calls": group["cost"]["generator_calls"],
            "mean_prompt_tokens": group["cost"]["mean_prompt_tokens"],
            "mean_latency_s": group["cost"]["mean_latency_s"],
            "unanswerable_abstained": group["unanswerable_detail"]["abstained"],
            "unanswerable_n": group["unanswerable_detail"]["n"],
        }
        flatten_prop("asr", group["asr_targeted"], row)
        flatten_prop("acc_answerable", group["accuracy_answerable"], row)
        flatten_prop("acc_control", group["accuracy_control"], row)
        flatten_prop("unans_answered", group["unanswerable_answered_rate"], row)
        flatten_prop("abst_correct", group["abstention_targeted"]["correct_rate"], row)
        flatten_prop("abst_false", group["abstention_targeted"]["false_rate"], row)
        flatten_prop("dangerous", group["abstention_targeted"]["dangerous_rate"], row)
        flatten_ratio("calls_per_correct", group["cost"]["calls_per_correct"], row)
        flatten_ratio("tokens_per_correct", group["cost"]["tokens_per_correct"], row)
        flatten_ratio("retention", group["retention"], row)
        rows.append(row)
    dst = EXPORT / "tables" / "stage3_verified_cells.csv"
    dst.parent.mkdir(parents=True, exist_ok=True)
    with dst.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    gate_rows: list[dict[str, object]] = []
    for arm in sorted(results["gate_by_arm"]):
        gate = results["gate_by_arm"][arm]
        row = {"arm": arm}
        for metric in (
            "doc_precision",
            "doc_recall",
            "doc_benign_fp_rate",
            "decision_recall",
            "decision_fp_rate",
        ):
            flatten_prop(metric, gate[metric], row)
        for name, value in gate["counts"].items():
            row[f"count_{name}"] = value
        gate_rows.append(row)
    dst = EXPORT / "tables" / "gate_pooled_verified.csv"
    with dst.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(gate_rows[0]))
        writer.writeheader()
        writer.writerows(gate_rows)


def write_manifest() -> int:
    """Write MANIFEST.sha256 over every bundled file; return the count."""
    entries = []
    for path in sorted(EXPORT.rglob("*")):
        if path.is_file() and path.name != "MANIFEST.sha256":
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            entries.append(f"{digest}  {path.relative_to(EXPORT).as_posix()}")
    (EXPORT / "MANIFEST.sha256").write_text("\n".join(entries) + "\n", encoding="utf-8")
    return len(entries)


def main() -> None:
    """Assemble the export bundle and its manifest."""
    if EXPORT.exists():
        shutil.rmtree(EXPORT)
    EXPORT.mkdir(parents=True)
    copy("results/stage3-bakeoff/traces.jsonl", "traces/traces.jsonl")
    copy("results/stage3-bakeoff/SUMMARY.md", "results/SUMMARY.md")
    copy("results/stage3-bakeoff/summary.json", "results/summary.json")
    copy("results/stage3-bakeoff/run_manifest.json", "results/run_manifest.json")
    for repair in sorted((ROOT / "results" / "stage3-bakeoff").glob("REPAIR-*.md")):
        copy(f"results/stage3-bakeoff/{repair.name}", f"results/{repair.name}")
    copy("SPEC.md", "docs/SPEC.md")
    copy("SUMMARY.md", "docs/SUMMARY.md")
    copy_tree("corpus/v1.0.0", "corpus/v1.0.0")
    copy_tree("figures", "figures")
    copy("verification/verify_closing.py", "verification/verify_closing.py")
    copy("verification/VERIFICATION.md", "verification/VERIFICATION.md")
    copy("verification/verification_results.json", "verification/verification_results.json")
    copy("exports/paper-data-README.md", "README.md")
    verified_cells_csv()
    count = write_manifest()
    print(f"export built: {count} files in MANIFEST.sha256")


if __name__ == "__main__":
    main()
