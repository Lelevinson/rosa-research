# Stage 1, lab stratum, tier 1 (EX-M against E1): first look, aggregate summary (2026-11-24, evening)

Run on the lab host on the owner's request ("if it is really done, help me do a quick analyze"), after the lab run ended tier 1 (1,781 done + 43 skipped = 1,824 cells; the chained watcher stopped Stage 1 at that point; 4 tier-2 cells had started). **Lab stratum only; never pooled with the laptop stratum.** Only aggregate numbers are kept here ([look.json](look.json)); no row, task id or trace left the lab. Same held-out pool (76 tasks), 4 core models, 3 seeds, planned 912 pairs, same frozen spec (sha256 `f31770471f77...`).

## How it was computed
- [analysis_rev3.py](../analysis_rev3_20261124/analysis_rev3.py), sha256 `52d451ce31fa4602...` (the version with the launcher-compaction fix; Codex re-review of that diff still pending, see the laptop report), wrapping the frozen `analyze_primary.py` (`8b18afc2e3a57196...`, unchanged). It ran on the lab host from a scratch folder `<LAB_PATH>/analysis-20261124` that holds only that one file plus symlinks to the Stage 1 release's frozen files. `check` first, then `analyze --prestart-expected 0 --result-look-approved --compaction-from <the Stage 1 bridge>` (the lab run has no pre-start cells). Input hashes are in `look.json`.
- **Quarantine rule (owner decision 2026-11-23):** paired exclusion is primary, worst case for M the sensitivity. **43 skipped cells**, all "two attempts reached the model": E1 bonsai-2:4b 11, E1 gpt-oss:20b 12, E1 qwen3.5:9b 3, E1 lfm3:1.7b 1 (27 for E1); EX-M gpt-oss:20b 12, EX-M lfm3:1.7b 3, EX-M bonsai-2:4b 1 (16 for EX-M). They fall in **33 pairs**; denominator **879 of 912**. No individual quarantine conflicted with a completed row; no cell pending; integrity checks (whole-plan join, outcome fields against the bridge's own compaction rule) passed on the first run.

## Result of the frozen decision rule (lab stratum)
| scope | pairs | supported EX-M / E1 | difference (points) | 95% interval | token ratio | 95% interval | verdict |
|---|---:|---|---:|---|---:|---|---|
| **primary (paired exclusion)** | 879 (76 tasks) | 332 / 297 | **+3.98** | +0.22 to +7.77 | **0.621** | 0.56 to 0.68 | **PASS** (a: lower bound above -5; b: ratio upper bound below 0.80) |
| sensitivity, worst case for M (outcome only) | 912 | 334 / 325 | +0.99 | -3.18 to +5.15 | n/a | n/a | criterion (a) alone holds |
FINAL; 0 unpaired cells; infrastructure rows 0% for both systems, not compromised. Interval: percentile bootstrap over tasks, 10,000 draws, seed 20261122.

## Secondary (labelled secondary)
| model | pairs | supported M / E1 | difference | 95% interval | token ratio |
|---|---:|---|---:|---|---:|
| qwen3.5:9b | 225 | 137 / 116 | +9.33 | +2.20 to +16.59 | 0.497 |
| gpt-oss:20b | 214 | 74 / 62 | +5.61 | -1.42 to +12.50 | 0.536 |
| lfm3:1.7b | 224 | 61 / 54 | +3.12 | -2.22 to +8.60 | 0.715 |
| bonsai-2:4b | 216 | 60 / 65 | -2.31 | -9.01 to +4.17 | 0.600 |
- **Without pairs containing a capped episode:** 189 pairs removed, 690 left, difference **+0.29** (-3.71 to +4.29), token ratio 0.662. On uncapped pairs the supported-complete difference is indistinguishable from zero; what remains is the token saving.
- **Name fix:** 6 answers rewritten, 0 flips either way; scored on the raw answer the difference is the same (+3.98).

## The two strata side by side (descriptive only; no pooled test was run, and none is implied)
| | laptop | lab |
|---|---|---|
| pairs analysed / planned | 889 / 912 | 879 / 912 |
| supported difference (points), 95% interval | +5.96 (+2.68 to +9.32) | +3.98 (+0.22 to +7.77) |
| token ratio, 95% interval | 0.669 (0.60 to 0.74) | 0.621 (0.56 to 0.68) |
| sensitivity (worst case for M) | +3.84 (+0.44 to +7.13) | +0.99 (-3.18 to +5.15) |
| difference without capped pairs | +2.36 (-1.60 to +6.32) | +0.29 (-3.71 to +4.29) |
| per model, supported difference: lfm3 / qwen3.5 / gpt-oss / bonsai | +11.4 / +10.1 / 0.0 / +1.8 | +3.1 / +9.3 / +5.6 / -2.3 |
Both strata give the frozen rule's PASS. They agree on the token saving (ratios 0.62 to 0.67) and on a positive qwen3.5 effect. They disagree on size for the other three models (signs differ for gpt-oss and bonsai), and both drop to about zero once capped pairs are removed. Because the same tasks and models are used on both machines, the strata are not independent replications of different tasks; they show how much the per-model numbers move between runs of the same design.

## What this does and does not establish
- It establishes what the frozen rule gives on this stratum's tier 1: no loss in supported-complete answers (lower bound above -5 points) and a token ratio clearly below 0.80. It does not establish an accuracy gain: the lab's sensitivity interval and its uncapped-pairs interval both include zero.
- It does not cover tiers 2 to 4, Stage 2 or Stage 3, or any cause of the per-model differences.

## Open search (unfiltered; no trace opened)
- E1 has more skipped cells than EX-M on both machines (lab 27 against 16, laptop 18 against 8), always "two attempts that reached the model", mostly bonsai and gpt-oss. The cause was not examined; paired exclusion removes those pairs, and the worst-case sensitivity counts a skipped E1 cell as a success for E1.
- 189 of 879 pairs (22%) contain a capped episode on the lab (212 of 889, 24%, on the laptop); the cap classes were not broken down.
- One GPU-contended episode is logged on the lab run (status counts); it was re-run under the queue's rule and is not a result.
- Stage 1 on the lab stopped at 1,785 done with 4 tier-2 cells; the chained watcher paused it as designed. The 4 tier-2 cells stay in the log.
