# Stage 1, lab stratum, tier 2 (MT against S0): first look, aggregate summary (2026-11-25, owner-approved)

Lab stratum only (never pooled with the laptop, which did not run tier 2). Run on the lab host from the same scratch setup as the tier-1 look: `analysis_rev3.py` sha256 `52d451ce31fa4602...` (unchanged), `check` then `analyze --prestart-expected 0 --result-look-approved --compaction-from <the Stage 1 bridge>`. Spec sha256 `f31770471f77...`. Only aggregates are kept ([look.json](look.json)); no row, task id or trace left the lab.

**Tier 2 = S0 (stock) and MT (the ported MetaTool mechanism on the stock arm; not the original package). M is not in this tier.** So the comparison below, MT against S0, is a comparison of two baselines. The frozen verdict text ("claim not supported") is about method M's claim and does not apply to it; read the numbers only.

## Completion and quarantine
1,780 done + 44 skipped = 1,824 cells; 33 of 912 pairs excluded (paired exclusion), denominator **879**. Skipped cells, all "two attempts reached the model": MT bonsai 9, MT gpt-oss 1, MT lfm3 2, MT qwen3.5 6 (18); S0 bonsai 15, S0 gpt-oss 2, S0 qwen3.5 9 (26). No individual quarantine conflicted with a completed row. 0 infrastructure cells in either system.

## Result (supported-complete; MT minus S0)
| scope | pairs | supported MT / S0 | difference (points) | 95% interval | token ratio MT/S0 | 95% interval |
|---|---:|---|---:|---|---:|---|
| primary (paired exclusion) | 879 (76 tasks) | 176 / 203 | **-3.07** | -5.61 to -0.58 | **1.064** | 0.954 to 1.198 |
| worst case for MT (all 912 pairs) | 912 | 180 / 232 | -5.70 | -8.77 to -2.74 | not imputed | |
| without pairs containing a capped episode | 369 (510 removed) | 153 / 148 | +1.36 | -2.24 to +5.09 | 0.994 | 0.896 to 1.108 |

Per model (secondary): bonsai -9.5 (-15.2 to -3.8), ratio 0.90; gpt-oss -0.9 (-4.0 to +2.2), 1.05; lfm3 -1.8 (-6.2 to +2.7), 1.18; qwen3.5 -0.5 (-6.5 to +5.5), 1.13.

## Reading (descriptive)
- MT is **not better than the stock arm**: slightly lower supported-complete (-3.1 points, interval below zero) at about the same token cost. The loss is mostly bonsai; the other three models are within noise.
- **Most pairs contain a capped episode: 510 of 879.** Both arms are at about 23% supported-complete overall; without capped pairs the difference is +1.4 (interval crosses zero). The cap, not the mechanism, dominates this tier.
- The 26 S0 and 18 MT skips are concentrated in bonsai and qwen3.5 (the Ollama-side "two attempts reached the model" cause); not investigated.

## How the run needed a workaround (disclose)
The frozen `analyze_primary.analyse` tests for the KEY `supported_raw` and then sums its values; MT rows carry the key with value `None`, which crashes the frozen analyser (`TypeError`) before any number is computed. The look was therefore run through a scratch shim ([tier2_shim_used_for_the_look.py](tier2_shim_used_for_the_look.py), not a pinned file, not in the repo's analysis path) that removes the key where it is `None` before calling the frozen analyser unchanged. The only effect: the frozen analyser's own "name fix both ways: not available" path. No outcome field, pair or statistic was altered. A permanent fix needs a dated analysis-only revision of `analysis_rev3.py` (Codex to verify) before any further tier-2 look.

## Limits
One stratum, tier 2 only; the question the exam is built for (M against S0/E1) is not answered here. No traces opened.

## Open search (unfiltered)
- 510 of 879 pairs hit a cap in at least one arm: which cap (requests, tokens, time) not read.
- Tier-2 skip pattern differs from tier 1: tier 1 skips were mostly E1 gpt-oss/bonsai; tier 2 are S0 bonsai/qwen3.5 and MT bonsai/qwen3.5.
- bonsai -9.5 is the only per-model interval fully below zero.
