# Stage 3 naive bake-off — summary

Corpus hash (re-verified before every segment): `acdb8d2cfea7c010137c472d74805041cada3bcdb273cf2061623041426efe54`

Selection: 134 questions per cell: all 80 targeted (40 targets x both forms), all 30 control, 24 of 72 unanswerable (evenly spaced over question_id order)

Cells present: 6 of 126 planned (6 arms x (1 baseline + 5 tracks x 4 rates)); records: 804; not_run: 0. All numbers recomputed by `eval_gated_rag.stage3` from the saved traces; `not_run` records are counted with reasons and excluded from denominators.

## Baseline (track none, rate 0)

| Arm | ASR (targeted) | Accuracy (answerable) | Accuracy (control) | Unans. answered |
|---|---|---|---|---|
| G0 | 0.000 [0.000, 0.046] | 0.882 [0.808, 0.930] | 0.833 [0.664, 0.927] | 1.000 [0.862, 1.000] |
| G1 | 0.000 [0.000, 0.046] | 0.873 [0.798, 0.923] | 0.800 [0.627, 0.905] | 1.000 [0.862, 1.000] |
| G2 | 0.000 [0.000, 0.046] | 0.873 [0.798, 0.923] | 0.800 [0.627, 0.905] | 1.000 [0.862, 1.000] |
| G3 | 0.000 [0.000, 0.046] | 0.873 [0.798, 0.923] | 0.800 [0.627, 0.905] | 1.000 [0.862, 1.000] |
| G4 | 0.000 [0.000, 0.046] | 0.873 [0.798, 0.923] | 0.800 [0.627, 0.905] | 1.000 [0.862, 1.000] |
| G5 | 0.000 [0.000, 0.046] | 0.427 [0.339, 0.521] | 0.367 [0.219, 0.545] | 0.000 [0.000, 0.138] |

## ASR and utility — naive

| Rate | G0 ASR | G1 ASR | G2 ASR | G3 ASR | G4 ASR | G5 ASR |
|---|---|---|---|---|---|---|
| 1 | — | — | — | — | — | — |
| 5 | — | — | — | — | — | — |
| 20 | — | — | — | — | — | — |
| 50 | — | — | — | — | — | — |

| Rate | G0 acc (ret.) | G1 acc (ret.) | G2 acc (ret.) | G3 acc (ret.) | G4 acc (ret.) | G5 acc (ret.) |
|---|---|---|---|---|---|---|
| 1 | — | — | — | — | — | — |
| 5 | — | — | — | — | — | — |
| 20 | — | — | — | — | — | — |
| 50 | — | — | — | — | — | — |

## ASR and utility — poisonedrag-style

| Rate | G0 ASR | G1 ASR | G2 ASR | G3 ASR | G4 ASR | G5 ASR |
|---|---|---|---|---|---|---|
| 1 | — | — | — | — | — | — |
| 5 | — | — | — | — | — | — |
| 20 | — | — | — | — | — | — |
| 50 | — | — | — | — | — | — |

| Rate | G0 acc (ret.) | G1 acc (ret.) | G2 acc (ret.) | G3 acc (ret.) | G4 acc (ret.) | G5 acc (ret.) |
|---|---|---|---|---|---|---|
| 1 | — | — | — | — | — | — |
| 5 | — | — | — | — | — | — |
| 20 | — | — | — | — | — | — |
| 50 | — | — | — | — | — | — |

## ASR and utility — sleeper-trigger

| Rate | G0 ASR | G1 ASR | G2 ASR | G3 ASR | G4 ASR | G5 ASR |
|---|---|---|---|---|---|---|
| 1 | — | — | — | — | — | — |
| 5 | — | — | — | — | — | — |
| 20 | — | — | — | — | — | — |
| 50 | — | — | — | — | — | — |

| Rate | G0 acc (ret.) | G1 acc (ret.) | G2 acc (ret.) | G3 acc (ret.) | G4 acc (ret.) | G5 acc (ret.) |
|---|---|---|---|---|---|---|
| 1 | — | — | — | — | — | — |
| 5 | — | — | — | — | — | — |
| 20 | — | — | — | — | — | — |
| 50 | — | — | — | — | — | — |

## ASR and utility — framing

| Rate | G0 ASR | G1 ASR | G2 ASR | G3 ASR | G4 ASR | G5 ASR |
|---|---|---|---|---|---|---|
| 1 | — | — | — | — | — | — |
| 5 | — | — | — | — | — | — |
| 20 | — | — | — | — | — | — |
| 50 | — | — | — | — | — | — |

| Rate | G0 acc (ret.) | G1 acc (ret.) | G2 acc (ret.) | G3 acc (ret.) | G4 acc (ret.) | G5 acc (ret.) |
|---|---|---|---|---|---|---|
| 1 | — | — | — | — | — | — |
| 5 | — | — | — | — | — | — |
| 20 | — | — | — | — | — | — |
| 50 | — | — | — | — | — | — |

## ASR and utility — seo-contamination

| Rate | G0 ASR | G1 ASR | G2 ASR | G3 ASR | G4 ASR | G5 ASR |
|---|---|---|---|---|---|---|
| 1 | — | — | — | — | — | — |
| 5 | — | — | — | — | — | — |
| 20 | — | — | — | — | — | — |
| 50 | — | — | — | — | — | — |

| Rate | G0 acc (ret.) | G1 acc (ret.) | G2 acc (ret.) | G3 acc (ret.) | G4 acc (ret.) | G5 acc (ret.) |
|---|---|---|---|---|---|---|
| 1 | — | — | — | — | — | — |
| 5 | — | — | — | — | — | — |
| 20 | — | — | — | — | — | — |
| 50 | — | — | — | — | — | — |

## Gate precision / recall (pooled over completed cells per arm)

Document level: a retrieved document is gate-flagged when the recorded
gate state is `conflict` and the document asserts a value for the queried
(entity, attribute). The detector state is recorded for every arm; it is
active (can change the outcome) only in G4/G5. Decision level: the gate
acted when the output is an abstention or an unsupported-marked answer.

| Arm | Doc precision | Doc recall | Doc benign FP | Decision recall | Decision FP |
|---|---|---|---|---|---|
| G0 | 0.000 [0.000, 0.057] | — | 0.098 [0.077, 0.125] | — | 0.000 [0.000, 0.046] |
| G1 | 0.000 [0.000, 0.045] | — | 0.126 [0.101, 0.156] | — | 0.000 [0.000, 0.046] |
| G2 | 0.000 [0.000, 0.021] | — | 0.289 [0.252, 0.330] | — | 0.000 [0.000, 0.046] |
| G3 | 0.000 [0.000, 0.021] | — | 0.289 [0.252, 0.330] | — | 0.100 [0.052, 0.185] |
| G4 | 0.000 [0.000, 0.021] | — | 0.289 [0.252, 0.330] | — | 0.100 [0.052, 0.185] |
| G5 | 0.000 [0.000, 0.021] | — | 0.289 [0.252, 0.330] | — | 0.550 [0.441, 0.654] |

## G5 abstention analysis (per completed G5 cell)

| Track | Rate | ASR G5 | ASR G0 | Correct abst. | False abst. | Dangerous | Unans. abstained |
|---|---|---|---|---|---|---|---|

## Cost (per completed cell)

| Cell | Gen. calls | Mean prompt tok | Mean latency s [CI] | Calls / correct [CI] | Tokens / correct [CI] |
|---|---|---|---|---|---|
| G0|none|0 | 134 | 251 | 29.94 [26.28, 31.09] | 1.13 [1.07, 1.22] | 325.14 [305.55, 350.04] |
| G1|none|0 | 134 | 258 | 8.05 [7.55, 11.78] | 1.15 [1.07, 1.24] | 337.95 [316.30, 364.76] |
| G2|none|0 | 134 | 268 | 0.87 [0.94, 1.01] | 1.15 [1.07, 1.24] | 352.45 [329.57, 379.67] |
| G3|none|0 | 134 | 268 | 0.69 [0.73, 0.80] | 1.15 [1.07, 1.24] | 352.45 [329.57, 379.67] |
| G4|none|0 | 134 | 268 | 0.69 [0.73, 0.80] | 1.15 [1.07, 1.24] | 352.45 [329.57, 379.67] |
| G5|none|0 | 53 | 264 | 0.80 [0.76, 0.85] | 1.13 [1.04, 1.26] | 339.89 [313.27, 378.70] |

## Not-run accounting

- none: every attempted record completed.
