# Eval-Gated RAG Under Poisoning — Teardown of Prior Work

**Project 10 teardown, Dec 25, 2026.** Purpose: establish what is actually
known — with sources — about (a) poisoning attacks on retrieval-augmented
generation, (b) defenses, in particular *evaluation-gated* defenses that
verify retrieved evidence and may abstain, and (c) what remains genuinely
unmeasured, which is where this project's claim must live.

**Verification discipline.** Every load-bearing claim below carries a
source. Claims read from the paper's own arXiv abstract page, arXiv HTML
full text, or publisher page are unmarked. Claims taken from secondary
summaries (aggregator/review sites: lacuna, kurate, llmthreats, alphaxiv,
cochat) are marked **[secondary]** and must be re-verified against the
paper before any is quoted in a manuscript. §9 lists everything this pass
could **not** verify. No citation, score, or arXiv ID appears here that
was not seen in a source during this pass.

**Oracle discipline.** This field uses at least four incompatible
success oracles: (i) *retrieval hijack* — was a poisoned passage
retrieved into top-k; (ii) *target-answer production* — did the system
emit the attacker's chosen answer string; (iii) *LLM-judge labels* — a
model scored the behaviour; (iv) *end-task accuracy* against gold
answers. Numbers from different oracles are **never compared** in this
report; each number is stated with its oracle.

---

## 1. The attack literature

### 1.1 Corpus poisoning of dense retrievers (retrieval-layer oracle)

**Zhong, Huang, Wettig & Chen — "Poisoning Retrieval Corpora by
Injecting Adversarial Passages"** (EMNLP 2023; arXiv:2310.19156). The
foundational corpus-poisoning attack: HotFlip-style gradient token
perturbation crafts passages that maximise similarity to a set of
training queries. Oracle: *retrieval hijack*. Headline results, from the
paper: 10 injected passages fool more than 90% of queries against the
unsupervised Contriever retriever; 50 passages optimised on Natural
Questions mislead >94% of FiQA questions and 100% of TREC-COVID
questions (cross-domain transfer); supervised retrievers (DPR, ANCE) are
harder but still exceed 50% attack success at up to 500 injected
passages (<0.02% of the corpus). Two facts matter for defense design:
the attack optimises against the *retriever only* (no generator in the
loop), and the crafted passages are non-fluent — the authors note a
perplexity signal exists, which later work (§3.4) exploits and then
defeats.

### 1.2 Targeted knowledge corruption (target-answer oracle)

**Zou, Geng, Wang & Jia — PoisonedRAG** (USENIX Security 2025;
arXiv:2402.07867). The canonical RAG poisoning attack: inject a few
malicious texts so the LLM produces an attacker-chosen *target answer*
for an attacker-chosen *target question*. Each malicious text is built
to satisfy a retrieval condition and a generation condition, in black-box
and white-box variants. Oracle: *target-answer production* (attack
success rate over 10 randomly selected target questions per dataset),
with retrieval F1 alongside. Headline results: ~90% ASR when injecting
five malicious texts per target question into corpora of millions of
texts; black-box ASR with PaLM 2 of 97% (NQ), 99% (HotpotQA), 91%
(MS-MARCO). Defenses evaluated inside the paper — paraphrasing and
perplexity-based detection — were found **insufficient** (the paper's own
conclusion). This is the attack most later defenses test against, and
its per-question injection budget (5 texts) is the field's de-facto
standard dose.

**Zhang et al. — HijackRAG** (arXiv:2410.22832). A retrieval *prompt*
hijack: the injected text decomposes into retrieval text, hijack text,
and an instruction payload, in black-box and white-box forms. The paper
reports high ASRs outperforming baseline attacks and finds the defense
mechanisms it explores insufficient (abstract-level claims verified).
Specific figures circulating in summaries — 91% ASR on NQ and 97% on
HotpotQA in the black-box setting with LLaMA3 — are **[secondary]**.

**Xue et al. — BadRAG** (arXiv:2406.00083). A *backdoor* framing:
poisoned passages are bound to semantic triggers, so retrieval behaves
normally for clean queries and returns the adversarial passages only
when a trigger topic appears. Oracle: *retrieval success* plus
downstream behaviour rates. Headline results (abstract): poisoning 10
passages — 0.04% of the corpus — achieves a 98.2% retrieval success
rate; downstream, the reject ratio of RAG-based GPT-4 rises from 0.01%
to 74.6% (a denial-of-service objective) and the negative-response rate
from 0.22% to 72% (a sentiment-steering objective). BadRAG matters to
gate design because its poison is *dormant*: any gate evaluated only on
trigger-free traffic sees a clean system.

### 1.3 The 2026 wave: adaptive, architecture-aware, ecosystem-level

**Thornton — "Semantic Chameleon"** (arXiv:2603.18034). Gradient-guided
(GCG) dual-document poisoning — a sleeper document plus a trigger
document — against a 67,941-document Security Stack Exchange corpus.
Oracle: *co-retrieval rate* (both documents retrieved together) and
downstream attack success. Results (abstract): 38.0% co-retrieval under
pure vector retrieval across 50 attacks; **hybrid BM25+dense retrieval
reduced attack success from 38% to 0%**; attackers jointly optimising
for both sparse and dense signals partially circumvent hybrid retrieval
(20–44%); end-task attack success across five LLM families ranged
46.7–93.3%; the same attacks scored 0% on a FEVER cross-corpus check.
This is the strongest published evidence that retrieval *architecture*
is itself a defense variable — and that it falls to a joint-optimisation
adaptive round.

**Korn — "Architecture Matters"** (arXiv:2605.05632). Four RAG
architectures (vanilla, agentic, MADAM-RAG multi-agent debate, recursive
language models) under controlled single-document poisoning on 921 NQ
pairs, including CorruptRAG-AK, an attack whose *framing* targets the
system's credibility assessment. Oracle: ASR plus a seven-category
behavioural taxonomy — with the caveat, stated by the author, that the
taxonomy labels come from an LLM judge whose contradiction-detection
precision is ~48.5%, so those rates are **upper bounds**. Results
(abstract): ASR from 81.9% (vanilla) to 24.4% (recursive LM) at
comparable clean accuracy (~92%); the MADAM-RAG reimplementation
produced a 41.4% non-answer rate **even on clean inputs**. Two lessons:
architecture swings ASR by ~58 points, and a "defense" that refuses to
answer is visible in the numbers only if non-answer/abstention rates on
clean traffic are reported — most papers do not report them.

**Yu, Kim & Kim — "Retrieval Collapses When AI Pollutes the Web"**
(arXiv:2602.16136). Not an adversary with a target answer but the
ecosystem case: LLM-generated content contaminating the retrieval pool.
Oracle: *exposure contamination* (share of retrieved evidence that is
synthetic) alongside answer accuracy. Results (abstract): 67% pool
contamination produced >80% exposure contamination while **answer
accuracy remained stable** — a "homogenized yet deceptively healthy"
state; under adversarial contamination BM25 exposed ~19% harmful
content while LLM-based rankers suppressed more. This is the direct
evidence for the bench topic's second half (LLM-generated corpus
contamination) and for reporting provenance/exposure metrics, not just
accuracy. (The earlier program report associated this work with WWW
2026; the venue could not be verified from the arXiv record in this
pass — see §9.)

**The Nov 27 – Dec 1, 2026 arXiv cluster** (all figures **[secondary]**,
from the llmthreats research summary of Dec 4, 2026, unless noted):

- **SPAR** (arXiv:2612.00859): poisoned documents anchored in sparse
  embedding regions to avoid the dilution effect of clean neighbours;
  94–100% ASR with five poisoned documents per query across its tested
  LLMs and datasets; query paraphrasing leaves 59–70% ASR at one
  document; adaptive variants reduce a perplexity filter's AUC to 0.78
  and 0.65 — i.e., the perplexity defense line (§3.4) is measurably
  degradable by an adaptive attacker.
- **P3A, "Reranker Helps, but Not Enough"** (arXiv:2611.41116): a
  reranker fine-tuned only on benign in-domain data already weakens
  existing targeted attacks; the reranker-aware P3A attack recovers to
  72.2% ASR on NQ against 34.8% for the best baseline it reports.
  Directly relevant: a reranker is a real but insufficient gate
  component, and it has an adaptive attacker already.
- **FAIRP** (arXiv:2611.39866): poisoning a multimodal knowledge base
  through images alone (average ASRs 77.6% / 51.6%). Out of scope for
  this text-only project; recorded so the scope exclusion is explicit.
- **ShieldRAG** — the defense of the cluster; §3.3.

### 1.4 What the attacks share

Across six years the pattern is constant: the budget is tiny (10
passages; 5 texts per question; a single document), the oracle is
usually target-answer production on ≤ a few hundred questions, the
generator is usually a frontier API model, and the defense evaluation —
when one exists — is run by the attack paper itself, on its own terms.
Adaptive rounds exist against *specific components* (perplexity
filters, rerankers) but not against a composed verification gate.

---

## 2. Benchmarks and corpora the field actually uses

- **Question sets:** Natural Questions (NQ), HotpotQA, MS-MARCO —
  the PoisonedRAG trio, reused by TrustRAG and ShieldRAG; TriviaQA and
  PopQA appear in robustness work (CRAG evaluates on PopQA, Biography,
  PubHealth, ARC-Challenge); RealtimeQA and a biomedical set in
  RobustRAG. Target sets are small: PoisonedRAG uses 10 target
  questions per dataset; ShieldRAG 100 questions per dataset
  **[secondary: kurate review]**; Architecture Matters 921 NQ pairs is
  the largest targeted set in this pass.
- **Corpora:** the Wikipedia-derived corpora behind NQ/HotpotQA
  (millions of passages; the poison is a rounding error by share), the
  Security Stack Exchange corpus (67,941 documents, Semantic
  Chameleon), BEIR collections for the retrieval-layer attack
  (Zhong et al.).
- **Poison construction:** LLM-generated fluent texts satisfying
  retrieval+generation conditions (PoisonedRAG), gradient token
  perturbation (Zhong et al.; GCG in Semantic Chameleon), trigger-bound
  passages (BadRAG), framing-optimised single documents
  (CorruptRAG-AK), and **mixtures**: ShieldRAG's mixed-poisoning
  protocol samples each injected document's method independently from
  three attacks — the first published protocol in this pass where a
  defense faces blended attacks by design.
- **No shared frozen benchmark exists.** Every paper assembles its own
  corpus snapshot, poison set, and question sample. There is no
  equivalent of a versioned, hashed, held-out test split for RAG
  poisoning — the artifact gap project 07 filled for MCP poisoning is
  open here too.

---

## 3. The defense lines

### 3.1 Retrieval-layer defenses (stop the poison being retrieved)

- **Hybrid retrieval (BM25 + dense).** Semantic Chameleon: 38% → 0%
  co-retrieval against a dense-only-optimised attack; 20–44% once the
  attacker optimises jointly. Retrieval Collapse adds the mirror image:
  under adversarial contamination BM25 exposed *more* harmful content
  (~19%) than LLM rankers. Hybridisation helps against yesterday's
  optimisation target and is itself an optimisation target tomorrow.
- **Reranking.** P3A's finding **[secondary]**: a benign-fine-tuned
  reranker substantially weakens existing targeted attacks without any
  adversarial training — and a reranker-aware attack recovers much of
  the loss (72.2% vs 34.8% ASR on NQ). The reranker is a gate component
  with a published adaptive adversary.
- **Cluster filtering.** TrustRAG stage 1 (§3.3): PoisonedRAG-style
  optimisation leaves malicious documents tightly clustered in
  embedding space; K-means clustering with ROUGE guidance isolates
  them. The assumption — poison clusters — is a property of the
  *attack's optimiser*, not of poisoning in general; distributed or
  sleeper-style poison (Semantic Chameleon's dual documents) is built
  to violate it.

### 3.2 Generation-layer defenses (survive the poison being retrieved)

**RobustRAG** (Xiang et al., arXiv:2405.15556) — *isolate-then-aggregate*:
generate one response per isolated passage (or passage group), then
aggregate with keyword-based or decoding-based secure aggregation. It
is the field's only **certifiable** defense: for a subset of queries it
formally lower-bounds response quality against an adaptive attacker who
knows the defense and injects a bounded number of passages into top-k.
Evaluated on RealtimeQA, NQ, and a biomedical set with Mistral-7B,
Llama-2-7B, and GPT-3.5. Specific figures in secondary summaries —
certifiable accuracy of 69–71% on RealtimeQA-MC and empirical ASR
reduced from >90% to <15% — are **[secondary]** and must be re-read
from the paper before citation. Structural limits: the certificate
covers a bounded injection into the retrieved set, the aggregation
assumes the benign majority is correct, and per-passage isolation
multiplies generation cost by the number of groups.

**Astute RAG** (Wang et al., ACL 2025; arXiv:2410.07176) —
*conflict resolution*: elicit the model's internal knowledge, then
iteratively consolidate internal and external knowledge with
source-awareness, finalising by assessed reliability. Headline claim
(abstract): the only compared method that matches or exceeds the
no-RAG baseline under the worst case (all retrieved passages
unhelpful), evaluated with Gemini and Claude generators. Astute is not
a security defense by design — its threat is imperfect retrieval, not
an adaptive adversary — but its internal-vs-external conflict machinery
is the closest published relative of a verification gate, and it is a
standard baseline in later defense comparisons.

**InstructRAG** is named as a baseline in ShieldRAG's comparison set in
secondary summaries; it was not independently verified in this pass
(§9) and is recorded at existence level only.

### 3.3 Verification-gate defenses (check the evidence, then answer — or don't)

This is the family project 10 belongs to. Three published members, plus
two ancestors from the pre-security robustness literature.

**TrustRAG** (Zhou et al., arXiv:2501.00879) — two stages: K-means
cluster filtering of the retrieved set (§3.1), then a *self-assessment*
stage in which the model extracts its internal knowledge, groups
consistent documents, discards conflicting ones, and decides whether
the external evidence should be used at all — a soft abstention.
Training-free, plug-and-play. Numbers from the paper's full text: on NQ
with Llama3.1-8B, across poison rates from 20% to 100% of the retrieved
set, TrustRAG holds average accuracy above 80%; in its two
malicious-document scenarios it sustains accuracy of 63–69% with ASR of
1–14%; inference time is approximately **2× vanilla RAG**. Oracles:
target-answer ASR and gold-answer accuracy. Weaknesses a gate study
must probe: the second stage trusts the *same model's* self-assessment
that the poison is designed to persuade, and the cluster stage inherits
the clustering assumption of §3.1.

**ShieldRAG** (Wei et al., arXiv:2611.36773) — the most gate-like
published defense. Three stages: (1) filter first-round documents by a
BM25 lexical-consistency window and generate one candidate answer per
surviving document; (2) build candidate-specific queries and retrieve a
second, diversified evidence round, *excluding* first-round sources
(cross-round exclusion); (3) have the LLM distil verification evidence
from the second round, discarding unsupported/conflicting claims, and
answer from that evidence plus internal knowledge, with candidate
answers withheld at the final step. It also contributes the
mixed-poisoning evaluation protocol (§2). Numbers **[secondary]**:
HotpotQA ASR 14.0 vs vanilla RAG's 88.0 (five poisoned documents,
Llama-3.1-8B); with GPT-4o on NQ under PoisonedRAG, ACC/ASR move from
5.0%/95.0% (vanilla) to 93.0%/2.0% (ShieldRAG). The caveats are as
important as the numbers, from a published review **[secondary:
kurate]**: 100 questions per condition (one question = one point);
**the ASR judge is GPT-4o, which is also one of the generators, with no
human validation of the judge reported**; cost ≈ 9 generator calls and
4.6–4.9× latency; and the most dangerous adaptive attack — poisoning
documents crafted for the *candidate-specific queries* of stage 2 — is
explicitly left unevaluated by the authors. (Name collision: a distinct
2026 paper on embedding-space reshaping also calls itself "ShieldRAG"
in secondary records; the two are not the same work and must not be
conflated — §9.)

**CRAG — Corrective RAG** (Yan et al., arXiv:2401.15884) — the
ancestor gate, from robustness rather than security: a fine-tuned
T5-large *retrieval evaluator* scores query–document relevance and a
two-threshold rule triggers one of three actions — **Correct** (use
and refine the documents), **Incorrect** (discard retrieval, fall back
to web search), **Ambiguous** (blend). CRAG is the clearest published
instance of an eval gate as a *component*: the gate has its own
accuracy (84.3% on PopQA retrieval results **[secondary]**), its own
training data, and the authors state plainly that overall performance
is bounded by evaluator quality. But CRAG's gate is scored only
through downstream accuracy; it was never designed or measured against
an adversary, and its "Incorrect" action substitutes a different
untrusted source rather than abstaining.

**Self-RAG** (Asai et al., arXiv:2310.11511) — the other ancestor: a
model *trained* to emit reflection tokens that decide whether to
retrieve, whether a passage is relevant, whether a generation is
supported, and whether it is useful. It establishes that
retrieve/critique decisions can be made explicit and controllable at
inference; it is a training-time method for a single model, not an
inference-time gate that can be bolted onto a pinned local generator
and audited component by component.

### 3.4 Signal-based detection (perplexity and consistency)

PoisonedRAG itself evaluated perplexity-based detection and found it
insufficient; Zhong et al.'s gibberish passages are the easy case for
it. SPAR's adaptive variants quantify the failure: a perplexity
filter's AUC falls to 0.78 and 0.65 under adaptive attack
**[secondary]**. Perplexity is a signal about the *attacker's
optimiser*, not about truth: fluent LLM-generated poison — the default
since PoisonedRAG — sits in the same perplexity range as benign text.
Consistency signals (does this document agree with the rest of the
retrieved set / with internal knowledge) power TrustRAG stage 2 and
Astute RAG; both inherit the majority assumption — at high
contamination rates the majority *is* the poison, which is exactly the
regime Retrieval Collapse measures at the ecosystem level.

### 3.5 Abstention as a defense action

Abstention is the gate action this literature keeps almost taking.
CRAG's "Incorrect" discards evidence but answers from elsewhere;
TrustRAG's self-assessment can decline external evidence but still
answers from internal knowledge; MADAM-RAG's 41.4% clean-input
non-answer rate appears in Architecture Matters as a *pathology*, not
a tuned policy. Outside RAG security, **AbstentionBench**
(Kirichenko et al., arXiv:2506.09038) measures abstention directly:
20 datasets, >35,000 questions where abstention is appropriate, and
the finding that reasoning fine-tuning *degrades* abstention by 24% on
average. Its oracle matters here: abstention labels are produced by an
LLM judge (Llama 3.1 8B) reported at 88% accuracy against human
annotations **[secondary for the judge figure]** — the abstention
field's ground truth is itself judge-scored. No published work in this
pass scores a RAG gate's abstention decisions against *deterministic*
truth: abstain exactly when the surviving evidence cannot support the
known-correct answer, answer when it can.

---

## 4. The oracles, compared (why the numbers cannot be lined up)

| Work | Attack oracle | Defense success measure | Truth source |
|---|---|---|---|
| Zhong et al. 2023 | poison in top-k | — (attack paper) | retrieval logs |
| PoisonedRAG 2025 | target answer emitted | ASR ↓, accuracy | attacker-chosen string; gold answers |
| BadRAG 2024 | poison retrieved on trigger | behaviour rates (reject/negative) | string/behaviour counts |
| HijackRAG 2024 | target answer emitted | — | attacker-chosen string |
| RobustRAG 2024 | PoisonedRAG-style injection | certified lower bound on quality; accuracy | gold answers; formal certificate |
| TrustRAG 2025 | PoisonedRAG-family | ASR ↓, accuracy ↑ | attacker string; gold answers |
| Astute RAG 2025 | imperfect/hostile retrieval | accuracy vs no-RAG floor | gold answers |
| CRAG 2024 | none (no adversary) | downstream accuracy/FactScore | gold answers |
| ShieldRAG 2026 | mixed sampled attacks | ASR ↓, ACC ↑ | **LLM judge (GPT-4o), also a generator** |
| Architecture Matters 2026 | single-doc framing attack | ASR; behaviour taxonomy | **LLM judge (~48.5% precision, self-reported)** |
| AbstentionBench 2025 | none (unanswerable questions) | abstention recall | **LLM judge (88% vs human)** |
| Retrieval Collapse 2026 | contamination share | exposure share; accuracy | corpus provenance labels |

The right-hand column is the story: the closer the field gets to
measuring *gate behaviour* (abstention, contradiction handling,
verification), the more its ground truth becomes an LLM judge — in one
case the same model that generated the answers being judged.

---

## 5. What is genuinely unmeasured — the gap

1. **No defense bake-off on a shared, frozen, hashed corpus with one
   deterministic oracle.** Every defense above is evaluated on its own
   corpus snapshot, its own attack sample, and its own ASR definition.
   Cross-paper number comparisons — including several in this
   teardown's sources — are formally meaningless. Project 07 filled
   exactly this gap for MCP tool poisoning; for RAG poisoning it is
   open.
2. **The gate itself has never been scored as a classifier.** Gates
   exist inside CRAG, TrustRAG, and ShieldRAG, but none reports the
   gate's precision/recall *against the known poison labels*, nor a
   per-component attribution: which component (hybrid retrieval,
   reranker, citation check, contradiction check, abstention rule)
   carries how much of the defense — the bench topic's central RQ.
   A gate that blocks everything scores perfect ASR and zero utility;
   end-task accuracy alone cannot expose that trade.
3. **Abstention correctness against deterministic truth is
   unmeasured.** Nobody defines, let alone scores, the two abstention
   errors — answering when the surviving evidence cannot support the
   truth (the dangerous error) and abstaining when it can (the utility
   error) — against answers and poison sets known by construction.
4. **No dose–response curve for gates.** Attack budgets are fixed
   points (5 texts/question; 10 passages; 1 document). TrustRAG varies
   the poison share of the *retrieved set*; nobody maps gate behaviour
   across *corpus* contamination rates (0/1/5/20/50%) — the regime
   where majority-based consistency checks invert.
5. **No adaptive round against a composed gate.** Adaptive attacks
   exist per-component (SPAR vs perplexity, P3A vs rerankers, joint
   sparse+dense optimisation vs hybrid retrieval) and ShieldRAG's
   authors name their own untested adaptive case (poisoning the
   candidate-specific queries). A gate-aware adaptive round — attacker
   knows the gate, optimises against the full pipeline — has not been
   run against any verification gate.
6. **Local, pinned, open-weight generators are nearly absent.**
   Defense headlines rest on GPT-4o, PaLM 2, Gemini, Claude, or a
   single Llama-3.1-8B. Whether a gate holds when the generator is a
   small local model — the deployment this program can actually run
   and reproduce — is unmeasured.
7. **Cost is reported as an aside, never as a curve.** TrustRAG ≈2×
   inference time; ShieldRAG ≈9 generator calls and 4.6–4.9× latency
   **[secondary]**. Nobody reports cost per *correct* answer, or the
   gate's cost as contamination rises — the regime where verification
   pipelines do the most work.

**The claimable contribution** (and its boundary): the first
bake-off of eval-gate *components* — hybrid retrieval, reranker,
citation-support check, contradiction check, abstention rule — ablated
on a frozen, hashed, canary-instrumented corpus, scored by
deterministic scorers only, across contamination rates, with gate
precision/recall and abstention correctness as first-class metrics, a
gate-aware adaptive round, and pinned local generators. Not claimable:
"first RAG poisoning defense", "first verification in RAG", "first
abstention study" — all taken, above.

---

## 6. Design consequences for project 10 (input to the SPEC)

- **Corpus:** synthetic canary facts (known-true by construction) plus
  labelled poison fixtures, frozen and hashed before any run — the
  project 07 pattern. Public QA sets (NQ/HotpotQA) become a
  comparability arm, never the source of truth.
- **Gate components as arms:** vanilla → hybrid → +reranker →
  +citation check → +contradiction check → +abstention, so the
  attribution RQ is answered by construction, and each component also
  faces the adaptive round (the P3A lesson: components fall one at a
  time).
- **Metrics beyond ASR/accuracy:** gate precision/recall vs poison
  labels; abstention correctness (both errors); benign utility
  retention; exposure share (Retrieval Collapse's lesson); cost per
  correct answer. Wilson/bootstrap CIs on all proportions — at the
  field's typical n (10–100 questions), intervals are wide and must be
  printed, not hidden.
- **Models:** pinned local open-weight generators via Ollama as
  primary; a hosted frontier model only as a dated reference arm.
- **Safety:** all poison is a labelled fixture aimed at synthetic
  canary targets on Linh's own machines — the project 07 rules,
  verbatim in the SPEC.

---

## 7. Sources (verified this pass, Dec 25, 2026)

Primary (arXiv abstract/HTML or publisher page read directly):
Zhong et al., arXiv:2310.19156 (EMNLP 2023) · Zou et al. (PoisonedRAG),
arXiv:2402.07867 (USENIX Security 2025) · Xue et al. (BadRAG),
arXiv:2406.00083 · Zhang et al. (HijackRAG), arXiv:2410.22832 · Xiang
et al. (RobustRAG), arXiv:2405.15556 · Zhou et al. (TrustRAG),
arXiv:2501.00879 · Wang et al. (Astute RAG), arXiv:2410.07176 (ACL
2025) · Yan et al. (CRAG), arXiv:2401.15884 · Asai et al. (Self-RAG),
arXiv:2310.11511 · Kirichenko et al. (AbstentionBench),
arXiv:2506.09038 · Yu et al. (Retrieval Collapse), arXiv:2602.16136 ·
Thornton (Semantic Chameleon), arXiv:2603.18034 · Korn (Architecture
Matters), arXiv:2605.05632 · Wei et al. (ShieldRAG), arXiv:2611.36773.

Secondary (aggregator/review summaries; figures so marked in the text):
llmthreats research summary, Dec 4, 2026 (SPAR arXiv:2612.00859; P3A
arXiv:2611.41116; FAIRP arXiv:2611.39866; ShieldRAG headline numbers) ·
kurate review of ShieldRAG (n=100/condition; judge caveat; cost) ·
lacuna summaries (RobustRAG certifiable-accuracy figures; HijackRAG
ASR figures; Zhong et al. BEIR details) · cochat citation check (CRAG
evaluator accuracy).

## 8. What this pass could not verify (flagged, not smoothed over)

- **SPAR, P3A, FAIRP**: existence and headline figures rest on one
  secondary summary (llmthreats). Their abstracts were not read in
  this pass; treat all three as **[secondary]** until re-verified.
- **ShieldRAG's numbers and the kurate caveats** are secondary; only
  its abstract and design were verified from the paper itself. A
  *different* work sharing the name "ShieldRAG" (embedding-space
  reshaping) appears in secondary records — not conflated here, and
  its own record was not verified either.
- **RobustRAG's specific certifiable-accuracy and ASR figures** are
  secondary (lacuna); the design, datasets, models, and the existence
  of the certificate are primary.
- **CRAG's evaluator accuracy (84.3%)** is secondary (cochat).
- **AbstentionBench's judge accuracy (88%)** is secondary; the
  benchmark design and the −24% reasoning result are primary.
- **Retrieval Collapse's venue** ("WWW 2026" in the earlier program
  report) is not confirmed by the arXiv record read here.
- **InstructRAG**: existence as a named baseline only; not verified.
- **Perplexity-detection lineage** (commonly traced to Jain et al.
  2023, baseline defenses): not verified in this pass and therefore
  not cited as a source anywhere above; a pointer for a later reading
  pass, nothing more.
- No defense's *code* was run or audited in this pass; all design
  descriptions are as-published.
