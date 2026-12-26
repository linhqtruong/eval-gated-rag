# Repair 002 — outage not_run cell removed for re-run (Dec 25, 2026)

**What happened.** During the naive segment, the M1→M2 LAN path
dropped (the same transient pattern seen in project 07's Stage 4
and DeskPilot's smoke). The cell in flight, `G4|naive|20`, failed
every question twice with `URLError: [Errno 65] No route to host`
and was recorded as 134 `not_run` records. The runner then died
before `G5|naive|20` (its local wrapper had already been SIGTERM'd
by a runtime restart; the remote process did not survive the
outage window). The M2 was verified reachable again before this
repair (Ollama `/api/tags` answering, embedder digest unchanged).

**Repair rule.** The pre-repair file is preserved verbatim as
`traces.outage-backup-002.jsonl`. The 134 outage `not_run`
records of `G4|naive|20` — and only those — were removed and the
remaining 2,948 records re-chained through `TraceWriter`
(chain verifies clean). Rationale: the SPEC's not_run accounting
covers items that cannot run; a transient network outage with
the host verified back is a re-run case, and accepting a full
cell of outage artefacts would have published a hole in the
dose–response grid labelled as data. The backup keeps the
evidence; this note keeps the decision auditable.

**Prevention / follow-up.** The naive segment was relaunched;
checkpointing skips the 16 completed naive cells and re-runs
`G4|naive|20`, `G5|naive|20`, and the six rate-50 cells. If a
dropout recurs, the same repair pattern applies — outage
not_run cells are identified by the uniform Errno 65 reason.
