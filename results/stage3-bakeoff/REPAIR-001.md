# Repair 001 — forked trace chain (Dec 25, 2026)

**What happened.** The first baseline-segment runner's local
SSH/exec wrapper was killed by a runtime SIGTERM, but the remote
python process on the M1 survived and kept appending. The
coordinator, seeing the wrapper die, relaunched the segment; the
second process resumed from the same trace file. Both processes
then appended concurrently to `traces.jsonl` with independent
chain state: 190 records, 132 distinct run keys, 58 duplicated
keys, hash chain forked from record 74.

**Detection.** A progress check showed 190 records in a cell that
holds only 134 questions; `ps` on the M1 showed both runner
processes alive. Both were killed before any further writes.

**Repair rule.** The forked file is preserved verbatim as
`traces.forked-backup-001.jsonl`. The repaired `traces.jsonl`
keeps, for each run key, the FIRST occurrence in file order
(every record in the file has status `ok`, so no ok/not_run
conflict existed), strips the stale hash fields, and re-chains
the 132 unique records in order through the project's
`TraceWriter`, seeded with the corpus hash. The repaired chain
verifies clean (`verify_chain` returns no problems).

**Prevention.** Before any future segment launch, check
`ps aux | grep bakeoff` on the M1: a segment is launched only
when no bakeoff process is running. A dead local wrapper does
NOT imply a dead remote runner.
