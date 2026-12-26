# Repair 004 — outage not_run cell removed for re-run (Dec 26, 2026)

**What happened.** During the sleeper-trigger segment, the
M1→M2 LAN path dropped a third time (same transient pattern as
repairs 002 and 003). The cell in flight,
`G4|sleeper-trigger|20`, failed every question twice with
`URLError: [Errno 65] No route to host` and was recorded as 134
`not_run` records; the runner then died before
`G5|sleeper-trigger|20`. The M2 was verified reachable again
before this repair (Ollama `/api/tags` answering from the M1).
The single `not_run` in `G0|sleeper-trigger|5` (Errno 54, one
item) is again NOT part of this repair: it stays in the data
under the SPEC's not_run accounting (see repair 003).

**Repair rule.** The pre-repair file is preserved verbatim as
`traces.outage-backup-004.jsonl`. The 134 outage `not_run`
records of `G4|sleeper-trigger|20` — and only those — were
removed and the remaining 9,380 records re-chained through
`TraceWriter` (chain verifies clean). Same rationale as repairs
002 and 003.

**Follow-up.** The sleeper-trigger segment was relaunched;
checkpointing skips the 16 completed sleeper cells and re-runs
`G4|sleeper-trigger|20`, `G5|sleeper-trigger|20`, and the six
rate-50 cells — the last 8 cells of the track.
