# Stage 2 (turtlesim actions), lab stratum: first look (2026-11-24, owner-approved), aggregates only

Run `stage2_lab_01`, lab, 3 seeds, 504 cells, state `finished`, 0 skipped, 0 contended, 0 unscored, 0 class (a). Script `stage2_analysis_20261124/analysis_stage2.py` (frozen, run unchanged on the lab host from the Stage 2 release; `check` then `analyze --result-look-approved`). Input hashes are in `look.json`. 14 held-out tasks x 4 models x 3 seeds = 168 pairs per comparison, none excluded. Laptop stratum NOT looked at here; strata are never pooled. No task content opened.

| comparison (supported-complete) | pairs | primary difference, points (95% interval) | token ratio (95% interval) | frozen verdict |
|---|---:|---|---|---|
| **XM vs XE1** (primary) | 168 | **+10.7** (+4.8 to +17.3); supported 152 vs 134 | **0.201** (0.146 to 0.301) | **PASS** (both criteria) |
| XM vs XS0 (descriptive) | 168 | +33.9 (+28.0 to +39.3); 152 vs 95 | 0.274 (0.224 to 0.338) | PASS |
| XE1 vs XS0 (descriptive) | 168 | +23.2 (+13.7 to +31.5); 134 vs 95 | 1.363 (0.925 to 1.843) | not the claim (cost bar not met) |

Worst-case-for-M sensitivity (XM vs XE1): identical to the primary (+10.7, +4.8 to +17.3), because no cell was skipped. Without pairs containing a capped episode: XM vs XE1 +10.8 (+4.8 to +17.3, 167 pairs); XM vs XS0 +12.1 (+5.7 to +18.1, 124 pairs, 44 removed); XE1 vs XS0 +1.6 (-6.9 to +9.8, 125 pairs).

Per model, XM vs XE1 (difference points, interval; token ratio): lfm3 +19.0 (+2.4 to +38.1; 0.31); qwen3.5 +4.8 (-4.8 to +14.3; 0.29); gpt-oss 0.0 (-7.1 to +7.1; 0.44); bonsai +19.0 (+4.8 to +33.3; 0.09). Per-model rows are secondary (42 pairs each).

Reading notes (descriptive, not tested):
- The XS0 baseline is dominated by one cause: **gpt-oss under XS0 ends in `validation_abort` in 35 of 42 cells** (5 supported), so the XM-vs-XS0 and XE1-vs-XS0 gaps are mostly gpt-oss; without capped pairs the XM-vs-XS0 gap falls from +33.9 to +12.1.
- Ending classes: XM 167 answered + 1 no_answer; XE1 168 answered; XS0 125 answered, 40 validation_abort (35 gpt-oss), 3 backend_error. No unscored, unresolved-motion or class (a) cells; validity thresholds untouched.
- Claim counter (claimed arrival x arrived), totals over 4 models x 42 cells: XM claimed and arrived 50, **claimed but did not arrive 2** (both qwen3.5), not claimed 8; XE1 46 / 0 / 14; XS0 39 / 0 / 21. Claims were applicable in 60-ish cells per system; 108 cells per system have no arrival claim to audit.
- `name_fix_both_ways` is not available (primary rows carry no raw-answer score), as in Stage 1.

Limits: one stratum (lab), one machine run, held-out tasks seen only as aggregates; the XS0 stock arm's validation aborts mean "XS0" partly measures the stock stack's schema failures, not only its decisions; no traces opened.

## Open search (unfiltered)
- gpt-oss/XS0: 35 validation aborts of 42; cause not read (no traces).
- XM no_answer: 1 cell (lfm3). XM claimed-not-arrived: 2 cells (qwen3.5). Not looked into.
- XE1 lfm3: 6 cells "not claimed, did not arrive" vs 0 in XM lfm3.
- Capped pairs: 1 (XM-XE1), 43 (XE1-XS0), 44 (XM-XS0): the cap hits XS0 almost exclusively.
