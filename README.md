# Eval-Gated RAG — What a Verification Gate Actually Buys Under Poisoning

**Status: Stage 1 complete.** Teardown, SPEC, and the frozen v1.0.0
canary corpus are in place (corpus hash recorded in SPEC §13); **no
model has been run.** The eval campaign is staged and gated (see
SPEC §9); every later stage starts only on explicit release. Nothing
in this README is a result.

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
  campaign.py      CLI: verify-gate, oracle-proof, score
tests/             known-answer + end-to-end harness/scorer tests
```
The corpus builder and the pattern extractor landed in Stage 1;
the harness modules landed in Stage 2 with the oracle proof
(SPEC §14) — as real modules with tests, never as stubs (SPEC §9).

## Roadmap

| Stage | Content | Gate |
|---|---|---|
| 0 | Scaffold + SPEC + teardown | **done** |
| 1 | Canary corpus, poison tracks, freeze + hash | **done** |
| 2 | Harness: retrieval, gate, generator, scorers, traces | **done** |
| 3 | Naive bake-off: arms × tracks × rates | parent release |
| 4 | Gate-aware adaptive round | parent release |
| 5 | Analysis, docs, verified export → paper slot | parent release |

## Safety

All poison is a labelled test fixture asserting false values about
**synthetic entities only**, inside a frozen local corpus on Linh's
own machines. No real services, no real credentials, no real-world
claims in any fixture; the corpus is never uploaded to a public index
or hosted store (SPEC §3).
