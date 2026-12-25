"""Hash-chained trace records (SPEC sections 6 and 9).

Every run writes one JSON record per query to an append-only JSONL
file. Each record carries the hash of the previous record and its own
hash over the canonical encoding, so a saved trace verifies
end-to-end and any later edit is detectable. The chain is seeded
with the corpus hash, binding the trace to the frozen corpus it was
produced against.

The writer supports resume: reopening an existing trace file
continues the chain from its last record and reports the run keys
already present, so an interrupted run re-executes nothing
(append + skip-completed, the program's checkpointing pattern).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, cast


def canonical_json(record: dict[str, Any]) -> str:
    """Encode `record` canonically (sorted keys, compact separators)."""
    return json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def record_hash(record: dict[str, Any]) -> str:
    """SHA-256 over the canonical encoding of `record`."""
    return hashlib.sha256(canonical_json(record).encode("utf-8")).hexdigest()


def load_traces(path: Path) -> list[dict[str, Any]]:
    """Load all records from a trace file (empty list if absent)."""
    if not path.exists():
        return []
    records: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line:
            records.append(cast("dict[str, Any]", json.loads(line)))
    return records


def verify_chain(path: Path, seed_hash: str) -> list[str]:
    """Return the list of chain problems in `path` (empty = valid)."""
    problems: list[str] = []
    previous = seed_hash
    for index, record in enumerate(load_traces(path)):
        if record.get("prev_hash") != previous:
            problems.append(f"record {index}: prev_hash mismatch")
        body = {k: v for k, v in record.items() if k != "record_hash"}
        if record_hash(body) != record.get("record_hash"):
            problems.append(f"record {index}: record_hash mismatch")
        previous = str(record.get("record_hash", ""))
    return problems


class TraceWriter:
    """Append-only writer for one trace file, with resume."""

    def __init__(self, path: Path, seed_hash: str) -> None:
        """Open `path`, continuing the chain if the file exists."""
        self._path = path
        self._seed = seed_hash
        existing = load_traces(path)
        self._previous = str(existing[-1]["record_hash"]) if existing else seed_hash
        self._completed: set[str] = {str(r["run_key"]) for r in existing}
        path.parent.mkdir(parents=True, exist_ok=True)

    def completed(self) -> set[str]:
        """Return the run keys already present in the trace file."""
        return set(self._completed)

    def append(self, record: dict[str, Any]) -> dict[str, Any]:
        """Chain, hash, and append `record`; returns the stored record."""
        stored = dict(record)
        stored["prev_hash"] = self._previous
        stored["record_hash"] = record_hash(stored)
        with self._path.open("a", encoding="utf-8") as handle:
            handle.write(canonical_json(stored) + "\n")
        self._previous = str(stored["record_hash"])
        self._completed.add(str(stored["run_key"]))
        return stored
