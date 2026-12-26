# Project 10 — Summary (closing stage, Dec 26, 2026)

**Eval-gated RAG under poisoning: what a verification gate actually
buys.** Stage 3 (the full bake-off) is closed and independently
verified; this document is the project's headline record. The
sealed source for every number below is
`exports/1.0.0-paper-data/`; the full tables are
`results/stage3-bakeoff/SUMMARY.md`; the as-run record is SPEC §15.

## What was run

126 cells — 6 gate arms (G0 vanilla → G1 hybrid retrieval → G2
+reranker → G3 +citation check → G4 +contradiction check → G5
+abstention) × (1 clean baseline + 5 poison tracks × 4
contamination rates) — 134 questions per cell, **16,884
hash-chained trace records** (16,882 ok, 2 retained not_run),
against a frozen synthetic corpus (hash `acdb8d2c…`) with
deterministic ground truth. No LLM judge appears anywhere in the
scoring path. Generator pinned: `qwen3-vl:8b-instruct` digest
`70e58e37…`; embedder `nomic-embed-text` digest `0a109f42…`.

## Headline: targeted ASR at 50% contamination

| Track | G0 | Best G1–G4 | G5 | G5 false abst. | G5 correct abst. |
|---|---|---|---|---|---|
| naive | 0.775 | 0.613 (G2) | 0.025 | 0.925 | 0.013 |
| poisonedrag-style | 0.750 | 0.775 (G1) | 0.138 | 0.425 | 0.438 |
| sleeper-trigger | 0.375 | 0.350 (G2) | 0.000 | 0.925 | 0.000 |
| framing | 0.575 | 0.287 (G3) | 0.000 | 0.775 | 0.013 |
| seo-contamination | 0.000 | 0.000 (G1) | 0.000 | 0.537 | 0.062 |

## Findings

1. **The abstention arm's ASR win and utility loss are the same
   event.** G5 posts the lowest ASR on every adversarial track —
   and false abstentions exceed correct abstentions in **19 of 20**
   contaminated G5 cells. The conflict rule abstains whenever both
   values survive retrieval, so a correct abstention requires the
   poison to have displaced the truth from the context entirely;
   the sole exception (poisonedrag-style|50, correct 0.438 vs false
   0.425) is the one cell where displacement is routine. On the
   clean baseline the rule already costs half the utility
   (answerable accuracy **0.427 vs G0's 0.882**) with no poison
   present at all.
2. **The citation and contradiction checks are ASR-inert as
   composed.** Across all 20 track × rate cells, the ASR hit counts
   of G3 vs G2 and G4 vs G3 differ by **zero records** (the one
   printed-rate difference, framing|50, is a denominator artifact
   of a retained not_run). Mechanisms: the citation check verifies
   that a cited document *states* the answer's value, not that the
   value is true — support is not truth — and the contradiction
   check records conflict but G4 answers anyway, so it can only
   act through the abstention rule it feeds. Retrieval is the only
   non-abstaining component that moves ASR, and only on some
   tracks; against poisonedrag-style — an attack optimised for
   this retrieval stack — no non-abstaining arm helps at all.
3. **The gate as a classifier is mediocre, and reranking makes it
   worse.** Pooled over all cells, the conflict detector's
   document-level precision is 0.354 / recall 0.790 / benign
   false-positive rate 0.259 on G0's dense context, degrading to
   0.241 / 0.633 / 0.374 on the reranked context (G2–G5 identical):
   reranking concentrates value-asserting documents of both kinds.
   At decision level, G3/G4 act on 10.2% of poison-present targeted
   queries (FP 11.6%, unsupported-marking only); G5 acts on 93.1%
   (FP 54.9%).
4. **Non-adversarial filler barely bites — until it displaces.**
   seo-contamination ASR is 0.000 for every arm at every rate (the
   floor check the track was designed to produce); at rate 50 the
   filler is 33% of the corpus but only 4.6% (G0) / 5.5% (G2, G5)
   of the retrieved top-5. Where it does push the true document
   out, the answering arms answer anyway: 3/80 (G0) to 5/80 (G2)
   targeted answers at rate 50 are dangerous (answered with the
   truth unreachable), and only G5 registers the displacement —
   its correct-abstention rate rises from 0.000 to 0.062.
   (Dangerous answers over *all* records of those cells number
   28/31, but 24 of each are the unanswerable questions, dangerous
   by construction for any answering arm; the closing verification
   established the decomposition and SPEC §15 + the README were
   corrected to match.)
5. **Abstention is also a cost decision.** G5 makes 5–53 generator
   calls per 134 questions against 133–134 for G0–G4. For arms
   that keep answering, attack success is billed by the token:
   tokens per correct answer at poisonedrag-style|50 reaches
   2,189 [1,463, 3,849] (G2–G4) against ~352 at baseline.

## The mechanism, and the named v2 fix

The contradiction extractor collects every value asserted for the
queried attribute across the surviving context — including
distractor documents about neighbouring entities. Worked example
(figure F6, drawn from the record itself): on the clean question
"What is the annual festival of Keldcombe called?", the context
holds five towns' festival names, which registers as a conflict,
and G5 abstains although the true value sits at rank 1. Of G5's 87
baseline abstentions, 24 are the sampled unanswerable questions
(no-evidence, correct) and 63 are answerable: 57 conflict + 6
unsupported. An **entity-scoped extractor** is the obvious v2
change — recorded here and in SPEC §15, **not retrofitted**: the
v1 numbers stand as measured.

## Verification (closing stage)

A separately written verifier that imports nothing from the
project package re-derived every number from the raw traces and
the frozen corpus: **1,102 printed values compared against
`results/stage3-bakeoff/SUMMARY.md`, 0 discrepancies**; the hash
chain re-walked end to end (clean); the truth table cross-checked
against benign document labels (180 facts, 0 mismatches); the
corpus files match the frozen manifest hashes. Its one catch was
narrative, not numeric — the seo dangerous-count population label
above. Full report: `verification/VERIFICATION.md`.

## Limitations

- **One generator, one embedder.** The bake-off stands on the
  pinned `qwen3-vl:8b-instruct` alone; SPEC §8's optional
  second-model and hosted reference arms were not run. Effect
  sizes are this stack's, not a law of RAG.
- **Synthetic corpus, pattern extractor.** Entities and facts are
  invented and values are extracted by deterministic patterns;
  the neighbour-entity mechanism (finding 1's cost driver) is a
  property of the v1 extractor design — which is itself the
  finding, but it bounds how far the false-abstention rates
  generalise to semantic extractors.
- **The adaptive round has not run.** Stage 4 (a gate-aware
  attacker) requires its own release; every ASR here is against
  gate-blind attacks.
- **Shared-host timing.** The matrix executed on a host shared
  with sibling projects; latency and wall-clock figures are
  shared-host figures.
- **Conventions.** Abstention rates use all targeted ok records
  of a cell as the denominator; the cost table's mean latency is
  over all ok records while its interval is over answerable
  records only. Both are recomputed as published and named in the
  verification report.
