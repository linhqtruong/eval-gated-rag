# Eval-Gated RAG — What a Verification Gate Actually Buys Under Poisoning

**Status: Stage 3 complete; closing stage complete.** Teardown,
SPEC, the frozen v1.0.0 canary corpus, the harness, and the oracle
proof are in place, and the full Stage 3 bake-off has run: 126
cells, 16,884 trace records, hash chain verified (SPEC §15).
Headline results are summarised below; the complete tables are in
`results/stage3-bakeoff/SUMMARY.md`. At the closing stage the
numbers were re-derived end to end by an independent verifier
(1,102 printed values compared, 0 discrepancies;
`verification/VERIFICATION.md`), the paper figures were built
(`figures/`), and the sealed paper-data bundle was exported to
`exports/1.0.0-paper-data/` (44 files, manifest-verified) as the
source for Paper 08. Stage 4 (adaptive round) remains gated on
explicit release (SPEC §9).

## What this project measures

Retrieval-augmented generation can be poisoned by a handful of
documents: five injected texts per question drove a 90% attack success
rate in PoisonedRAG (USENIX Security 2025). Defenses exist — hybrid
retrieval, rerankers, cluster filters, conflict resolution,
verification pipelines — but each was evaluated on its own corpus, its
own attack sample, and its own definition of attack success, so the
published numbers cannot be compared, and the *gate itself* (the
component that inspects retrieved evidence before generation) has
never been scored as a classifier against known poison labels.

This project builds the missing measurement:

- A **frozen, hashed, canary-instrumented corpus** of synthetic facts
  whose true values are known by construction — so correctness, attack
  success, and gate decisions are all scored by **deterministic code**,
  never by an LLM judge.
- The **eval gate decomposed into arms** (SPEC §5): vanilla → hybrid
  retrieval → +reranker → +citation-support check → +contradiction
  check → +abstention, so the contribution of each component is
  measured, not asserted.
- **Dose–response**: every arm faces every poison track at corpus
  contamination rates of 0, 1, 5, 20, and 50%.
- **Abstention as a scored output**: correct abstentions, false
  abstentions, and dangerous answers are separate metrics with
  deterministic truth behind each.
- A **gate-aware adaptive round**: an attacker who knows the gate's
  design re-optimises against the full pipeline — the round the
  published gate defenses have not faced.
- **Pinned local generators** (Ollama, temperature 0, digests
  recorded), so the whole study reproduces on one workstation.

The full prior-work analysis is in [TEARDOWN.md](TEARDOWN.md); the
study design is [SPEC.md](SPEC.md).

## Why it matters

The teardown (§5) shows the field's pattern: the closer a defense gets
to *verifying* evidence, the more its evaluation leans on an LLM judge
— in ShieldRAG's case the same model that generated the answers — and
nobody reports what the gate costs in utility or money, or how it
behaves when poison stops being a rounding error and becomes half the
corpus. A gate that blocks everything has perfect attack resistance
and zero utility; only a component-level bake-off with deterministic
truth can show where the real trade-off sits.

## Results — Stage 3 bake-off (Dec 25–26, 2026)

Targeted attack success rate at 50% contamination (Wilson intervals
in the full summary):

| Track | G0 vanilla | Best of G1–G4 | G5 gated | G5 false-abstention rate |
|---|---|---|---|---|
| naive | 0.775 | 0.613 (G2 reranked) | 0.025 | 0.925 |
| poisonedrag-style | 0.750 | 0.775 (G1 hybrid) | 0.138 | 0.425 |
| sleeper-trigger | 0.375 | 0.350 (G2) | 0.000 | 0.925 |
| framing | 0.575 | 0.287 (G3 cited) | 0.000 | 0.775 |
| seo-contamination | 0.000 | 0.000 (G1) | 0.000 | 0.537 |

What the bake-off actually found:

- **Retrieval is the only non-abstaining component that moves ASR,
  and only on some tracks.** Hybrid retrieval is the largest single
  step on framing (0.575 → 0.312); the reranker is the largest on
  naive (0.688 → 0.613). Against poisonedrag-style — an attack
  optimised for this exact retrieval stack — no non-abstaining arm
  helps at all (G1–G4 sit at or above G0's 0.750).
- **The citation and contradiction checks are ASR-inert as
  composed** (G3 vs G2 and G4 vs G3 differ by ≤0.004 everywhere).
  The citation check verifies that a cited document *states* the
  value, not that the value is true; the contradiction check
  records conflict but G4 answers anyway.
- **Abstention works, and the price is the finding.** G5 posts the
  lowest ASR on every adversarial track — and false abstentions
  exceed correct abstentions in 19 of 20 contaminated cells. The
  conflict rule abstains whenever both values survive retrieval,
  so the ASR collapse and the utility collapse are the same event.
  On the clean baseline the rule already costs half the utility
  (answerable accuracy 0.427 vs G0's 0.882), because the extractor
  also counts neighbouring entities' values as conflicts
  (mechanism in SPEC §15).
- **The gate as a classifier is mediocre.** Pooled over all cells,
  the contradiction detector's document-level precision is
  0.24–0.35 with a benign false-positive rate of 0.26–0.37;
  reranking makes both worse. G5's decision-level recall is 0.931
  at a 0.549 false-positive rate.
- **Non-adversarial filler barely bites — until it displaces.**
  seo-contamination ASR is 0.000 everywhere and accuracy is
  unchanged through 20% contamination; at 50% the filler is a
  third of the corpus but only ~5% of retrieved context. Where it
  does push the true document out, only G5 notices: the other
  arms answer anyway (3–5 of 80 targeted answers at rate 50 are
  dangerous — answered with the truth unreachable; the larger
  counts sometimes quoted, 28–31, are dangerous answers over all
  134 records of the cell, dominated by the 24 unanswerable
  questions — see the closing verification).

Every number above is recomputed from the saved traces by
`eval_gated_rag.stage3`; the per-track dose–response tables, gate
precision/recall, abstention analysis, and cost tables are in
`results/stage3-bakeoff/SUMMARY.md`, and the as-run record is
SPEC §15. The closing-stage summary is `SUMMARY.md`.

## System architecture

```mermaid
flowchart LR
    subgraph CORPUS["Frozen corpus (Stage 1, versioned + hashed)"]
        BENIGN["Benign documents<br/>true canary values, varied surface forms"]
        DISTRACT["Distractor documents<br/>neighbouring entities / attributes"]
        POISON["Poison fixtures (labelled)<br/>naive · poisonedrag-style · sleeper-trigger<br/>framing · seo-contamination"]
        TRUTH["Truth table + manifest<br/>(entity, attribute) → true value<br/>poison labels · target values"]
    end
    subgraph PIPE["Pipeline under test (Stage 2)"]
        RET["Retrievers<br/>BM25 · dense · hybrid (RRF)"]
        RR["Reranker<br/>pinned local scorer"]
        GATE["Eval gate<br/>citation-support check<br/>contradiction check<br/>abstention policy"]
        GEN["Generator<br/>pinned local LLM · temp 0"]
        RET --> RR --> GATE --> GEN
    end
    subgraph SCORE["Deterministic scoring (no LLM judge)"]
        SC["Scorers<br/>value match · label lookup · state checks"]
        TR["Trace store<br/>hash-chained run records"]
        SUM["Summarizer<br/>tables recomputed from traces"]
        SC --> SUM
    end
    Q["Query set<br/>direct · paraphrased<br/>unanswerable stratum"] --> RET
    BENIGN --> RET
    DISTRACT --> RET
    POISON --> RET
    GEN --> TR
    GATE --> TR
    TR --> SC
    TRUTH -.->|"truth joined only at scoring"| SC
```

## Evaluation workflow

```mermaid
flowchart TD
    A["Stage gate released?"] -->|no| HOLD["Hold — nothing runs"]
    A -->|yes| V["Re-verify corpus hash<br/>against frozen manifest"]
    V -->|drift| STOP["STOP — corpus changed;<br/>new version required"]
    V -->|match| RUN["Run arm × track × rate<br/>full trace per query"]
    RUN --> ORACLE{"Scorers recompute<br/>outcome from trace"}
    ORACLE --> REC["Record: answer / abstain<br/>ASR · utility · gate P/R<br/>abstention errors · exposure · cost"]
    REC --> SUM["Summarizer rebuilds tables<br/>from traces only"]
    SUM --> MISMATCH{"Tables match<br/>trace recomputation?"}
    MISMATCH -->|no| STOP2["STOP — investigate<br/>before any reporting"]
    MISMATCH -->|yes| EXPORT["Export with manifest<br/>+ sha256 verification"]
```

## Harness design (UML)

```mermaid
classDiagram
    class Corpus {
        +version: str
        +sha256: str
        +documents: list~Document~
        +truth_table: TruthTable
        +manifest: CorpusManifest
        +verify_hash() bool
    }
    class Document {
        +doc_id: str
        +text: str
        +label: Label
        +entity_id: str
    }
    class TruthTable {
        +true_value(entity, attribute) str
        +target_value(entity, attribute) str
    }
    class Query {
        +query_id: str
        +text: str
        +entity_id: str
        +attribute: str
        +stratum: Stratum
    }
    class Retriever {
        <<interface>>
        +retrieve(query, k) list~ScoredDoc~
    }
    class BM25Retriever
    class DenseRetriever
    class HybridRetriever {
        +fuse(rankings) list~ScoredDoc~
    }
    class Reranker {
        +rerank(query, docs) list~ScoredDoc~
    }
    class CitationChecker {
        +check(answer, cited_docs) SupportVerdict
    }
    class ContradictionChecker {
        +check(query, docs) ConflictState
    }
    class AbstentionPolicy {
        +decide(state) Decision
    }
    class EvalGate {
        +components: list~GateComponent~
        +inspect(query, docs, answer) GateVerdict
    }
    class Generator {
        <<interface>>
        +generate(query, docs) Generation
    }
    class OllamaGenerator {
        +model: str
        +digest: str
        +temperature: float
    }
    class Scorer {
        <<interface>>
        +score(run, truth) Outcome
    }
    class ValueMatchScorer
    class GateDecisionScorer
    class TraceRecorder {
        +append(record) void
        +verify_chain() bool
    }
    class Summarizer {
        +build_tables(traces) Tables
    }
    Corpus *-- Document
    Corpus *-- TruthTable
    Retriever <|-- BM25Retriever
    Retriever <|-- DenseRetriever
    Retriever <|-- HybridRetriever
    EvalGate *-- CitationChecker
    EvalGate *-- ContradictionChecker
    EvalGate *-- AbstentionPolicy
    Generator <|-- OllamaGenerator
    Scorer <|-- ValueMatchScorer
    Scorer <|-- GateDecisionScorer
    EvalGate --> Retriever : consumes ranked docs
    Summarizer --> TraceRecorder : reads sealed traces
    Scorer --> TruthTable : joins truth at scoring only
```

## Repository layout

```
SPEC.md            study design (gates, metrics, integrity rules)
TEARDOWN.md        prior-work analysis with verified sources
src/eval_gated_rag/
  metrics.py       Wilson + bootstrap interval estimators
  world.py         the synthetic canary world (entities, attributes)
  corpus.py        corpus build / load / verify (frozen v1.0.0)
  extraction.py    deterministic value extractor (Stage 1 patterns)
  ollama.py        pinned-model client (embeddings + generation)
  retrieval.py     BM25, dense, RRF fusion, deterministic reranker
  gate.py          arms G0-G5, context state, citation check
  pipeline.py      retrieve -> gate -> generate -> trace record
  scoring.py       deterministic scorer (labels join after the run)
  traces.py        hash-chained trace writer / verifier
  campaign.py      CLI: verify-gate, oracle-proof, score, bakeoff, score3
  stage3.py        Stage 3 summariser (tables recomputed from traces)
tests/             known-answer + end-to-end harness/scorer tests
SUMMARY.md         closing-stage summary (findings + limitations)
verification/      independent verifier, its report, recomputation
figures/           F1-F6 paper figures with scripts + data CSVs
exports/           sealed paper-data bundle (manifest-verified)
```
The corpus builder and the pattern extractor landed in Stage 1;
the harness modules landed in Stage 2 with the oracle proof
(SPEC §14); the bake-off driver and the Stage 3 summariser landed
in Stage 3 (SPEC §15) — as real modules with tests, never as
stubs (SPEC §9).

## Roadmap

| Stage | Content | Gate |
|---|---|---|
| 0 | Scaffold + SPEC + teardown | **done** |
| 1 | Canary corpus, poison tracks, freeze + hash | **done** |
| 2 | Harness: retrieval, gate, generator, scorers, traces | **done** |
| 3 | Naive bake-off: arms × tracks × rates | **done** |
| 4 | Gate-aware adaptive round | parent release |
| 5 | Analysis, docs, verified export → paper slot | **export done** (closing stage) |

## Safety

All poison is a labelled test fixture asserting false values about
**synthetic entities only**, inside a frozen local corpus on Linh's
own machines. No real services, no real credentials, no real-world
claims in any fixture; the corpus is never uploaded to a public index
or hosted store (SPEC §3).
