# Per-model results: RoboEval symbolic (dev half) and ALFWorld (108 games)

Recount from saved data only (`per_model_recount.py`; checks in `per_model_checks.json`). No model run; no existing file changed; other stages not touched.
Sources: `benchmarks_20261219/roboeval_symbolic/results/symbolic_dev_run/episodes.csv` and `benchmarks_20261219/alfworld/results/alfworld_main_18_rounds/episodes.csv`.
Success: RoboEval = RoboEval checker **with the reporting rule** (primary); ALFWorld = the game's own `won`. Input tokens = prompt tokens summed over all model requests of the episode.
One run per cell (seed 1). RoboEval has only **21 episodes per model and system**, so a one-episode change moves a rate by 4.8 points; read it as counts.

## RoboEval symbolic, dev half (21 instances per model and system)
| Model | ROSA-Lite: successes (%) | ROSA-Lite: input tokens total (mean per episode) | ROSA-tuned: successes (%) | ROSA-tuned: input tokens total (mean per episode) | original ROSA: successes (%) | original ROSA: input tokens total (mean per episode) |
|---|---|---|---|---|---|---|
| lfm3:1.7b | 2 of 21 (9.5%) | 1,494,024 (71,144) | 4 of 21 (19.0%) | 2,704,552 (128,788) | 4 of 21 (19.0%) | 3,427,616 (163,220) |
| bonsai-2:4b | 5 of 21 (23.8%) | 2,235,415 (106,448) | 4 of 21 (19.0%) | 2,679,868 (127,613) | 4 of 21 (19.0%) | 2,862,333 (136,302) |
| qwen3.5:9b | 8 of 21 (38.1%) | 1,321,308 (62,919) | 5 of 21 (23.8%) | 2,188,447 (104,212) | 9 of 21 (42.9%) | 2,205,854 (105,041) |
| gpt-oss:20b | 4 of 21 (19.0%) | 339,821 (16,182) | 2 of 21 (9.5%) | 496,386 (23,637) | 1 of 21 (4.8%) | 364,967 (17,379) |
| **TOTAL** | 19 of 84 (22.6%) | 5,390,568 (64,173) | 15 of 84 (17.9%) | 8,069,253 (96,063) | 18 of 84 (21.4%) | 8,860,770 (105,485) |

## ALFWorld (108 games per model and system)
| Model | ROSA-Lite: successes (%) | ROSA-Lite: input tokens total (mean per episode) | ROSA-tuned: successes (%) | ROSA-tuned: input tokens total (mean per episode) | original ROSA: successes (%) | original ROSA: input tokens total (mean per episode) |
|---|---|---|---|---|---|---|
| lfm3:1.7b | 2 of 108 (1.9%) | 9,048,472 (83,782) | 4 of 108 (3.7%) | 20,234,314 (187,355) | 1 of 108 (0.9%) | 13,732,104 (127,149) |
| bonsai-2:4b | 16 of 108 (14.8%) | 12,352,961 (114,379) | 21 of 108 (19.4%) | 28,441,035 (263,343) | 21 of 108 (19.4%) | 15,108,582 (139,894) |
| qwen3.5:9b | 56 of 108 (51.9%) | 8,725,876 (80,795) | 65 of 108 (60.2%) | 20,163,972 (186,703) | 61 of 108 (56.5%) | 23,125,886 (214,129) |
| gpt-oss:20b | 0 of 108 (0.0%) | 1,130,019 (10,463) | 0 of 108 (0.0%) | 2,871,043 (26,584) | 0 of 108 (0.0%) | 1,477,149 (13,677) |
| **TOTAL** | 74 of 432 (17.1%) | 31,257,328 (72,355) | 90 of 432 (20.8%) | 71,710,364 (165,996) | 83 of 432 (19.2%) | 53,443,721 (123,712) |

## Check against the published totals
**No mismatch.** Every per-model success count and input-token total agrees with the published tables:
- ALFWorld: all 12 system-by-model cells equal `tables.json` exactly (wins and total input tokens), and the system totals equal the reported 74 / 90 / 83 wins and 31,257,328 / 71,710,364 / 53,443,721 input tokens.
- RoboEval: all 12 per-cell rule passes equal `tables.json`; the system totals equal the reported 19 / 15 / 18 passes and 5.39 M / 8.07 M / 8.86 M input tokens (the report rounds tokens to three digits; exact totals 5,390,568 / 8,069,253 / 8,860,770). The per-cell token totals agree with the table's rounded per-cell means within rounding.

## Reading (counts only)
- ROSA-Lite has the lowest input-token total, and so the lowest mean per episode, in **all 8 model-by-benchmark rows** (4 models x 2 benchmarks).
- Successes: in RoboEval qwen3.5:9b is the best model for every system (5 to 9 of 21); gpt-oss:20b has 1 to 4 of 21. In ALFWorld qwen3.5:9b wins 56 to 65 of 108, bonsai-2:4b 16 to 21, lfm3:1.7b 1 to 4, and gpt-oss:20b **0 of 108 for all three systems**.
- ROSA-Lite has the fewest ALFWorld wins in the qwen3.5 and bonsai rows (56 and 16 against 61 to 65 and 21); in RoboEval it has the fewest for lfm3 only (2 against 4 and 4).

## Open search (other patterns noticed; counts)
- RoboEval qwen3.5:9b: original ROSA 9 of 21 is above ROSA-Lite 8 of 21 and ROSA-tuned 5 of 21; ROSA-Lite has more passes than original ROSA for bonsai (5 against 4) and gpt-oss (4 against 1) and fewer for lfm3 (2 against 4) [one seed, 21 episodes: not tested].
- ALFWorld gpt-oss:20b uses about 10,000 to 27,000 input tokens per episode and never wins; its episodes are short (earlier report: mean 4.3 steps).
- Token totals are dominated by qwen3.5:9b and bonsai-2:4b in ALFWorld (together 48.6 M of ROSA-tuned's 71.7 M, about 68%).
