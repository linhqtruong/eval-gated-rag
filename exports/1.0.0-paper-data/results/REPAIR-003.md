# Repair 003 — outage not_run cell removed for re-run (Dec 25, 2026)

**What happened.** During the sleeper-trigger segment, the
M1→M2 LAN path dropped again (same transient pattern as repair
002). The cell in flight, `G1|sleeper-trigger|5`, failed every
question twice with `URLError: [Errno 65] No route to host` and
was recorded as 134 `not_run` records; the runner then died
before `G2|sleeper-trigger|5`. The M2 was verified reachable
again before this repair (Ollama `/api/tags` answering from the
M1). The single `not_run` in `G0|sleeper-trigger|5`
(`q000082`, Errno 54, one item whose two attempts hit a
connection reset while its cell otherwise completed) is NOT
part of this repair: it stays in the data under the SPEC's
not_run accounting, as recorded at checkpoint 007.

**Repair rule.** The pre-repair file is preserved verbatim as
`traces.outage-backup-003.jsonl`. The 134 outage `not_run`
records of `G1|sleeper-trigger|5` — and only those — were
removed and the remaining 8,174 records re-chained through
`TraceWriter` (chain verifies clean). Same rationale as repair
002: a full cell of uniform network-outage artefacts is a
re-run case, not data; the backup keeps the evidence and this
note keeps the decision auditable.

**Follow-up.** The sleeper-trigger segment was relaunched;
checkpointing skips the completed cells and re-runs
`G1|sleeper-trigger|5` plus the 15 remaining sleeper cells.
