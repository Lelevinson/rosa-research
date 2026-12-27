# Stage 1, lab stratum, tier 3 (ablations): first look, aggregate summary (2026-11-27, owner-approved)

Lab stratum only (the laptop did not run tier 3). Tier 3 finished at about 03:00 on 2026-11-27: 2,683 done + 53 skipped = 2,736 cells. Aggregates only ([look_EX-NO_MENU.json](look_EX-NO_MENU.json), [look_EX-NO_FINISH.json](look_EX-NO_FINISH.json), [look_EX-NO_ERRORTEXT.json](look_EX-NO_ERRORTEXT.json)); no row, task id or trace left the lab. `analysis_rev3.py` sha256 `52d451ce31fa4602...` unchanged; `check` then `analyze --result-look-approved --compaction-from <the Stage 1 bridge>`; spec `f31770471f77...`.

## What is compared, and a disclosed workaround
Tier 3 holds only the three ablation arms (M without its short menu, without the structured finish tool, without errors-as-text). **M itself is a tier-1 system**, so each comparison pairs the ablation arm's tier-3 cell with M's tier-1 cell for the same (task, model, seed). `analysis_rev3.py` supports one tier per comparison, so the look ran through a scratch shim ([tier3_shim_used_for_the_look.py](tier3_shim_used_for_the_look.py), not a pinned file) that (1) lets the pair builder take M's cells from tier 1, and (2) drops `supported_raw` where it is `None` (same crash workaround as the tier-2 look). The frozen analyser, the join checks, the quarantine rule and the outcome-field check ran unchanged; every comparison reported 0 unpaired cells and no integrity problem. **Cross-tier pairing is NOT a frozen analysis**: treat it as a first look and have Codex confirm it (or add it to a dated analysis-only revision) before any claim. The frozen verdict text ("claim supported/not supported") is about M against E1 and is not used here.

Number convention: difference = **M minus the ablation arm**, supported-complete rate in points. Positive = removing the component hurts M. Token ratio = M tokens / arm tokens (below 1 = M cheaper). Quarantine rule applied: paired exclusion is primary (a pair is dropped if either cell was skipped, including M's tier-1 skips), worst case for M is the sensitivity. 0 infrastructure cells; no system flagged.

| arm removed | pairs (of 912) | supported M / arm | M minus arm (95% interval) | token ratio M/arm | worst case for M | without capped pairs |
|---|---:|---|---|---:|---|---|
| **short menu** (EX-NO_MENU) | 885 | 334 / 358 | **-2.7** (-6.1 to +0.8) | **0.685** (0.63 to 0.75) | -4.9 (-8.9 to -1.0) | **-4.3** (-7.9 to -0.8), 739 pairs |
| **structured finish** (EX-NO_FINISH) | 880 | 331 / 301 | **+3.4** (+0.8 to +6.0) | **0.858** (0.79 to 0.94) | +0.9 (-2.1 to +3.7) | +2.0 (-1.0 to +5.1), 699 pairs |
| **errors as text** (EX-NO_ERRORTEXT) | 892 | 334 / 295 | **+4.4** (+1.5 to +7.3) | **1.458** (1.30 to 1.63) | +3.4 (+0.3 to +6.5) | -0.8 (-3.6 to +2.0), 623 pairs |

Per model, M minus arm (points): short menu: lfm3 -6.2, qwen3.5 -5.3, bonsai -7.3 (each interval below zero), **gpt-oss +8.4** (+0.9 to +15.7). Structured finish: qwen3.5 **+14.5** (+7.9 to +21.1), others within noise. Errors as text: **gpt-oss +13.0** (+6.6 to +19.7), others within noise. 

Skipped cells in tier 3: 53, all "two attempts reached the model" (per arm x model counts are in each look file). Pairs excluded per comparison (arm's own skips plus M's tier-1 skips): 27 (no menu), 32 (no finish), 20 (no errortext).

## Reading (descriptive, not a verdict)
- **Short menu:** removing it does **not** hurt correctness; three of four models do better without it and gpt-oss is the exception. What the menu buys is cost: M uses about 69% of the no-menu arm's tokens.
- **Structured finish:** removing it lowers supported-complete by about 3.4 points (a qwen3.5 effect), at a modest token difference (0.86).
- **Errors as text:** removing it lowers correctness by about 4.4 points (a gpt-oss effect), but M then spends **46% more tokens** than the arm without it; without capped pairs the correctness difference is about zero. So the component trades tokens for correctness mostly on gpt-oss.
- Capped pairs are common (146 to 269 of about 890 pairs); the uncapped rows are lower-powered and flip two of the signs.

## Limits
One stratum; cross-tier pairing by shim (not frozen, no Codex check); M's tier-1 rows were run 1 to 3 days before the ablation arms (same frozen code and models; time drift, e.g. the 14 to 35 contended episodes, not examined). No traces opened. Per-model rows are secondary.

## Open search (unfiltered)
- gpt-oss is the outlier in two of three comparisons (+8.4 against no-menu, +13.0 against no-errortext) while the other models go the other way or nowhere.
- The no-menu arm has a lower token cost for M but the lowest uncapped difference (-4.3): is the menu's benefit only fewer tokens?
- The no-errortext arm has M at 1.46x tokens; errors as text probably prolong episodes: not read.
- Tier 3 skip pattern: bonsai, gpt-oss and lfm3 under EX-NO_ERRORTEXT; not investigated.
