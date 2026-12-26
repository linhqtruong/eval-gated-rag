# Figures — Project 10 paper set

All figures are scripted from `data/` CSVs, which `build_data.py`
extracts from the independent verifier's recomputation
(`verification/verification_results.json`) — the figures plot
verified numbers, not the campaign summariser's. Render with
`make_figures.py` (PNG + PDF per figure). Every figure was visually
inspected after rendering.

| Figure | Content | Data |
|---|---|---|
| F1 `fig1-asr` | ASR vs contamination rate per track, arms G0/G2/G5, Wilson CIs | `data/f1_asr.csv` |
| F2 `fig2-abstention` | The abstention trade-off at 50%: G5 false vs correct abstention rates per track | `data/f2_abstention.csv` |
| F3 `fig3-utility` | Answerable accuracy vs rate, G0 vs G5 (clean-baseline cost 0.427 vs 0.882 visible at rate 0) | `data/f3_utility.csv` |
| F4 `fig4-gate` | Gate as a classifier by arm: document-level precision/recall/benign-FP and decision-level recall/FP, pooled | `data/f4_gate.csv` |
| F5 `fig5-cost` | Generator calls per cell (log scale): G5's 5–53 vs G0–G4's 133–134 | `data/f5_cost.csv` |
| F6 `fig6-mechanism` | Worked example from the actual record `G5|none|0|q000019`: five towns' festival values counted as one conflict | `data/f6_worked_example.json` |
