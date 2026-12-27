# Stage 1, lab stratum, cross-tier look (tier 1 against tier 2): aggregate summary (2026-11-26, owner-approved)

Written for: the owner and teammates who need the numbers and their limits. Lab stratum only (run `stage1_lab_20261123`, spec sha256 `f31770471f77...`, same held-out pool of 76 tasks, 4 core models, 3 seeds); never pooled with the laptop, which has no tier 2. The rules were fixed in [PLAN.md](PLAN.md) (commit `487c97e`) before any outcome was read and are the same rules as the tier-1 and tier-2 looks. Only aggregates are kept ([look.json](look.json)); no row, task id or trace left the lab.

**These are secondary comparisons: no pass/fail verdict is given.** The frozen analyser prints a verdict for any comparison; it was removed from `look.json` and is not used. Numbers and intervals only.

## How it was run
`analysis_rev4.py` (sha256 `2fe27bdee068...`, [dated analysis-only revision](../analysis_rev4_20261126/analysis_rev4.py), Codex-reviewed, see the disclosure below) wrapping the frozen `analyze_primary.py` (`8b18afc2e3a57196...`, unchanged). On the lab host from a new scratch folder (`analysis-20261126-crosstier`, same layout as `analysis-20261124`: the one script plus symlinks to the Stage 1 release's frozen files), CPU only, run at `nice` 10, no queue or GPU job touched. For each comparison: `check` first (outcome-blind), then `analyze --prestart-expected 0 --result-look-approved --compaction-from <the Stage 1 bridge>`. All three `check` runs: status analysable, **912 planned pairs each (confirmed before `analyze`)**, no pending cell, 3,561 done + 87 skipped cells over the two tiers (= 43 + 44, as in the tier looks), integrity and outcome-field checks passed. Interval: task-clustered percentile bootstrap, 10,000 draws, seed 20261122. Pairs = same (task, model, seed), primary system from tier 1, baseline system from tier 2.

## Completion and quarantine (all skips: "two attempts reached the model"; no individual quarantine conflicted with a completed row; 0 infrastructure rows in every system)
| system (tier) | skipped cells by model |
|---|---|
| EX-M (1) | gpt-oss 12, lfm3 3, bonsai 1 (16) |
| E1 (1) | bonsai 11, gpt-oss 12, qwen3.5 3, lfm3 1 (27) |
| S0 (2) | bonsai 15, qwen3.5 9, gpt-oss 2 (26) |
| MT (2) | bonsai 9, qwen3.5 6, lfm3 2, gpt-oss 1 (18) |

Paired exclusion (primary): comparison 1 drops **39** of 912 pairs (denominator **873**), comparison 2 drops **33** (**879**), comparison 3 drops **42** (**870**). The denominators differ because different cells are skipped.

## Results (supported-complete; first-named minus second-named; all FINAL, 0 unpaired cells)
| # | comparison | pairs (tasks) | supported first / second | difference (points) | 95% interval | token ratio | 95% interval |
|---|---|---:|---|---:|---|---:|---|
| 1 | **EX-M (tier 1) vs S0 (tier 2)** | 873 (76) | 326 / 206 | **+13.75** | +9.36 to +18.32 | **0.759** | 0.678 to 0.846 |
| 2 | EX-M (tier 1) vs MT (tier 2) | 879 (76) | 329 / 179 | **+17.06** | +12.46 to +21.79 | **0.718** | 0.622 to 0.818 |
| 3 | E1 (tier 1) vs S0 (tier 2) | 870 (76) | 294 / 205 | **+10.23** | +7.05 to +13.49 | **1.212** | 1.085 to 1.359 |

Sensitivity, worst case for the **first-named** system (skipped first-named cell = failure, skipped second-named cell = success, all 912 pairs; tokens not imputed): 1: +11.18 (+6.47 to +16.01), 334 / 232; 2: +14.91 (+10.09 to +19.74), 334 / 198; 3: +7.24 (+3.40 to +11.07), 298 / 232. (The raw output's note says "worst case for M"; for comparison 3 it is the worst case for E1.)

**Without pairs containing a capped episode** (descriptive):
| # | pairs left (removed) | supported first / second | difference | 95% interval | token ratio | 95% interval |
|---|---|---|---:|---|---:|---|
| 1 | 501 (372) | 222 / 197 | +4.99 | +0.64 to +9.20 | 0.582 | 0.528 to 0.639 |
| 2 | 434 (445) | 184 / 178 | +1.38 | -2.67 to +5.47 | 0.617 | 0.532 to 0.709 |
| 3 | 481 (389) | 204 / 184 | +4.16 | +0.64 to +7.86 | 0.899 | 0.825 to 0.984 |

## Per model (secondary): difference in points (95% interval), token ratio
| model | 1: EX-M vs S0 | 2: EX-M vs MT | 3: E1 vs S0 |
|---|---|---|---|
| bonsai-2:4b | +7.51 (0.0 to +14.88), 0.93 | +17.43 (+10.36 to +25.00), 1.04 | +10.53 (+2.91 to +18.31), 1.52 |
| gpt-oss:20b | +27.78 (+19.44 to +36.41), 1.53 | +28.70 (+20.18 to +37.44), 1.46 | +22.22 (+15.00 to +30.09), 2.87 |
| lfm3:1.7b | +9.78 (+4.00 to +16.07), 0.69 | +12.11 (+6.33 to +18.30), 0.59 | +7.05 (+2.64 to +11.56), 0.99 |
| qwen3.5:9b | +10.05 (+3.26 to +16.51), 0.46 | +10.36 (+2.71 to +17.89), 0.42 | +1.38 (-4.59 to +7.27), 0.92 |

Pairs per model are 209-227 (see `look.json`). The per-model intervals are unadjusted and secondary.

Name fix (comparisons 1, 2; EX-M side): 6 answers rewritten, 0 flips either way; scored on the raw answer the difference is identical. Comparison 3 has no raw score (E1 rows carry none): "not available".

## Reading (descriptive)
- **M against the original stock arm S0 (headline for RQ1):** M is supported-complete about **+14 points** more often, at about **0.76x** the tokens. The interval for the supported difference excludes zero under paired exclusion and under the worst case for M.
- **E1 against S0:** the better prompt plus error text alone is about **+10 points** at **1.21x** the tokens (more tokens, not fewer). M against E1 in tier 1 was +3.98; the sum of +10.2 and +4.0 is close to +13.7, but that additivity was not tested.
- **M against MT:** +17 points at 0.72x the tokens. This reuses the earlier tier-2 finding that MT is slightly worse than S0 (-3.07).
- **The gain is largest for gpt-oss** (+22 to +29 points in all three). S0 and MT supported only 14 and 12 of about 216 gpt-oss pairs; the cause was not examined.
- **The pooled token ratio is token-weighted**, so it follows the models that use most tokens (bonsai and lfm3 under S0 and MT: 20-30 million tokens each against 1.5 million for gpt-oss). Per model the token ratio for gpt-oss is **above 1** for all comparisons (M uses more tokens than S0 there), for bonsai it is about 1, and the saving comes from qwen3.5 (0.42-0.46) and lfm3 (0.59-0.69).
- **Capped episodes matter again:** 372-445 of about 875 pairs contain a capped episode. On the uncapped pairs the M advantage over S0 is +5.0 (interval above zero) and over MT +1.4 (interval includes zero), so a large part of the pooled gain comes from pairs where a baseline episode hit a cap.

## What this does and does not establish
Establishes: on this lab run, for these 76 held-out tasks and 4 models, the three tier-1 systems and tier-2 systems differ in supported-complete rate and total tokens by the amounts above, with task-clustered intervals, under the pre-stated quarantine rule. The numbers come from the frozen analyser's statistics on plan-derived pairs and a clean integrity gate.
Does not establish:
- **A matched comparison.** Tier 1 and tier 2 were scheduled in different queue blocks and times (tier 1 on 23-24 November; tier 2 after the Stage 2 interleaving, from the night of 24 November). Within-tier pairs share a block and a model session; these pairs do not. A time, block or Ollama-state effect cannot be separated from the system difference. This look is therefore weaker evidence than the within-tier looks.
- **A mechanism.** M differs from S0 in prompt, tool menu, finish tool, error text, executor and name fix at once; the look does not say which part produces the difference (the tier-3 ablations, not looked at, are for that).
- **A verdict or a pooled result.** Secondary comparisons, one stratum, no pooling with the laptop, no multiplicity correction across the 3 + 12 per-model + 3 capped rows.
- Anything about live robot task success (Stage 2 and 3) or about models outside the four.
- That the bootstrap handles the seed/task dependence fully: only task clustering is modelled.

## Disclosure of code change and review status
- New dated analysis-only revision `analysis_rev4.py` (commit `cb90c41`; sha256 `2fe27bdee068...`): (A) optional `--baseline-tier`, pairs the primary system's cell in its tier with the baseline system's cell in its tier; (B) omits `supported_raw` when it is `None` (replaces the scratch shim of the tier-2 look). No change to scoring, outcome fields, quarantine logic or statistics; the frozen analyser is byte-identical. 31 synthetic tests pass (22 inherited from rev 3, 9 new; the `supported_raw` test fails without the fix).
- **Codex review: APPROVE FOR THE LOOK**, no blocker ([record](../analysis_rev4_20261126/CODEX_REVIEW_REV4.md)). Two minor items were left unfixed so the reviewed bytes ran: same system name in two tiers is not rejected (irrelevant here); the raw output's sensitivity note says "worst case for M" (relabelled above). Codex asked for the 912 pairs to be confirmed in `check`: done.
- **Not covered:** rev 4 inherits the launcher-compaction outcome-field check that was added to `analysis_rev3.py` in commit `60a8ffe`. **Codex's re-review of that fix is still not recorded**, so all Stage 1 numbers, including these, stay provisional on that point.
- The review ran Codex read-only on the committed diff; it could not re-run the tests, which were run by Claude Code.

## Open search (unfiltered)
- gpt-oss under S0/MT has very low supported rates (14 of 216 and 12 of 216 pairs) and only about 6.8-7.2k tokens per episode against 10.4k for M and 19.6k for E1: possibly an early-ending pattern; not read, no trace opened. The gpt-oss gain of 22-29 points rests on it.
- Skip counts are concentrated in bonsai and gpt-oss (E1, EX-M) and bonsai and qwen3.5 (S0, MT), all the Ollama-side "two attempts reached the model" cause; not investigated.
- 372-445 capped pairs per comparison: which cap (requests, tokens, time) is not read.
- bonsai: M against S0 interval touches zero (0.0 to +14.9) while M against MT is clearly positive (+17.4), consistent with MT being worse than S0 on bonsai (-9.5 in the tier-2 look).
- qwen3.5: E1 against S0 is about zero (+1.4) while M against S0 is +10.0, i.e. for this model the gain over S0 appears with M, not with the prompt and error text alone (descriptive, one model, unadjusted).
- No trace, row or task id was opened for this look.
