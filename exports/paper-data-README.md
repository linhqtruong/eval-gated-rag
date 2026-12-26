# Export 1.0.0 — paper data bundle (Project 10, Stage 3)

Sealed at the closing stage, Dec 26, 2026. This bundle is the sole
source for Paper 08's numbers. Every file is listed in
`MANIFEST.sha256` (verify from this directory:
`shasum -a 256 -c MANIFEST.sha256`).

## Contents

- `traces/traces.jsonl` — the raw Stage 3 trace file: 16,884
  hash-chained records (16,882 ok + 2 retained not_run), sha256
  `e651347c523c8f5ffdfe8126fc9a49356752f9af83228372ff5ee5818abeb808`.
- `results/` — the campaign's own summary (`SUMMARY.md`,
  `summary.json`), the run manifest, and the four repair records
  (REPAIR-001..004) that document the trace-chain incidents and
  their handling.
- `tables/stage3_verified_cells.csv` — one row per cell (126) with
  every headline metric, generated from the independent verifier's
  recomputation, not from the campaign summariser.
- `tables/gate_pooled_verified.csv` — the pooled gate
  precision/recall table with its raw counts.
- `figures/` — F1–F6 (PNG + PDF), the scripts that render them,
  and the data CSVs they plot (themselves extracted from the
  verifier's results; F6's data is the worked-example record
  extracted from the raw traces).
- `docs/SPEC.md` — the study design including the §15 as-run
  record (with the closing-stage correction to the
  seo-contamination paragraph).
- `docs/SUMMARY.md` — the project summary written at the closing
  stage.
- `corpus/v1.0.0/` — the frozen corpus exactly as run (documents,
  labels, questions, truth table, manifest; corpus hash
  `acdb8d2cfea7c010137c472d74805041cada3bcdb273cf2061623041426efe54`).
- `verification/` — the independent verifier
  (`verify_closing.py`, imports nothing from the project package),
  its report (`VERIFICATION.md`), and its full recomputation
  (`verification_results.json`): 1,102 printed values compared
  against `results/SUMMARY.md`, 0 discrepancies; hash chain
  re-walked clean; truth table cross-validated against benign
  labels (180 facts, 0 mismatches).

## Provenance

- Campaign: Stage 3 bake-off, Dec 25–26, 2026, 126 cells
  (6 arms × (1 baseline + 5 tracks × 4 rates)), 134 questions per
  cell, run on the M2 host against the pinned generator
  `qwen3-vl:8b-instruct` (digest `70e58e37…`) and embedder
  `nomic-embed-text` (digest `0a109f42…`), temperature 0.
- The 2 not_run records (`G0|sleeper-trigger|5|q000082`,
  `G2|framing|50|q000282`, single-item Errno 54 connection resets)
  are retained and excluded from denominators, per SPEC §7.
- One narrative defect was found and corrected at this stage:
  SPEC §15's seo-contamination paragraph originally quoted the
  dangerous-answer counts over all 134 records of a cell (28/31)
  as targeted counts; the targeted counts are 3/80 (G0) and 5/80
  (G2). The correction is recorded in §15, the README, the project
  SUMMARY, and the verification report.
- Rebuild: `python verification/build_export.py` from the repo
  root regenerates this bundle (the builder lives with the
  verifier; the manifest is rewritten last).
