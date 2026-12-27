# Per-model results: Stage 1 (lab), Stage 2 turtlesim (lab), Stage 3 Nav2

Recount from saved data only (`per_model_stages_recount.py`, checks in `per_model_stages_checks.json`). No model run; no existing file changed; no held-out task, trace or per-task row opened.
ROSA-Lite = EX-M / XM, ROSA-tuned = E1 / XE1, original ROSA = S0 / XS0. A "run" is one episode (cell).
**What each set could give.** Stage 1 and 2: only the per-model aggregates stored in the published `look.json` files were read. They hold success counts and **total tokens (input + generated), summed over the analysed pairs**; they do **not** hold input-only tokens or medians, so those are **not available** (not estimated). The table gives the mean total tokens per run, which is exact arithmetic on the stored sums, and is labelled as total tokens, not input tokens. Stage 3: the numeric columns of the owner-approved scoring file (`per_cell.csv`: system, model, input tokens, success, ending class; no task text, task labels not read) give input tokens per run, so mean **and** median are given.

## Stage 1, lab (76 held-out tasks, 3 seeds; successes = supported-complete answers of the paired runs analysed)
Two published looks, each on its own pair set after the paired exclusion of skipped cells: ROSA-Lite against ROSA-tuned (879 of 912 pairs) and ROSA-Lite against original ROSA (a cross-tier look, 873 pairs, runs scheduled in different blocks). So ROSA-Lite appears twice, with slightly different counts. Numbers in brackets = mean total tokens per run.

| Model | ROSA-Lite vs ROSA-tuned look: ROSA-Lite successes | ROSA-tuned successes | total tokens ROSA-Lite / ROSA-tuned (mean per run) | ROSA-Lite (cross-tier pairs) successes | original ROSA successes | total tokens ROSA-Lite / original ROSA (mean per run) |
|---|---|---|---|---|---|---|
| lfm3:1.7b | 61 of 224 (27.2%) | 54 of 224 (24.1%) | 17,712,959 (79,076) / 24,764,722 (110,557) | 61 of 225 (27.1%) | 39 of 225 (17.3%) | 17,806,428 (79,140) / 25,634,123 (113,929) |
| bonsai-2:4b | 60 of 216 (27.8%) | 65 of 216 (30.1%) | 20,455,910 (94,703) / 34,103,912 (157,888) | 59 of 213 (27.7%) | 43 of 213 (20.2%) | 20,050,906 (94,136) / 21,469,216 (100,794) |
| qwen3.5:9b | 137 of 225 (60.9%) | 116 of 225 (51.6%) | 5,116,302 (22,739) / 10,301,078 (45,783) | 132 of 219 (60.3%) | 110 of 219 (50.2%) | 5,009,021 (22,872) / 10,865,441 (49,614) |
| gpt-oss:20b | 74 of 214 (34.6%) | 62 of 214 (29.0%) | 2,246,112 (10,496) / 4,193,127 (19,594) | 74 of 216 (34.3%) | 14 of 216 (6.5%) | 2,250,483 (10,419) / 1,472,470 (6,817) |
| **TOTAL** | 332 of 879 (37.8%) | 297 of 879 (33.8%) | 45,531,283 (51,799) / 73,362,839 (83,462) | 326 of 873 (37.3%) | 206 of 873 (23.6%) | 45,116,838 (51,680) / 59,441,250 (68,088) |

Input tokens (average, median): **not available**. Median total tokens: **not available**. Successes are "of the pairs analysed" (not of 912 per system); the per-model pair counts are in the tables.

## Stage 2 turtlesim, lab (14 held-out tasks x 4 models x 3 seeds = 42 runs per model and system, no exclusions)
Numbers in brackets = mean total tokens per run.

| Model | ROSA-Lite successes | ROSA-tuned successes | original ROSA successes | total tokens ROSA-Lite (mean per run) | ROSA-tuned | original ROSA |
|---|---|---|---|---|---|---|
| lfm3:1.7b | 37 of 42 (88.1%) | 29 of 42 (69.0%) | 29 of 42 (69.0%) | 346,478 (8,249) | 1,129,969 (26,904) | 1,073,148 (25,551) |
| bonsai-2:4b | 40 of 42 (95.2%) | 32 of 42 (76.2%) | 31 of 42 (73.8%) | 272,285 (6,483) | 2,969,368 (70,699) | 1,774,618 (42,253) |
| qwen3.5:9b | 36 of 42 (85.7%) | 34 of 42 (81.0%) | 30 of 42 (71.4%) | 323,496 (7,702) | 1,118,078 (26,621) | 1,026,789 (24,447) |
| gpt-oss:20b | 39 of 42 (92.9%) | 39 of 42 (92.9%) | 5 of 42 (11.9%) | 194,217 (4,624) | 442,489 (10,535) | 277,687 (6,612) |
| **TOTAL** | 152 of 168 (90.5%) | 134 of 168 (79.8%) | 95 of 168 (56.5%) | 1,136,476 (6,765) | 5,659,904 (33,690) | 4,152,242 (24,716) |

Input tokens (average, median): **not available**. Median total tokens: **not available**. ROSA-Lite is identical in both published comparisons (checked).

## Stage 3 Nav2 (laptop, 9 held-out tasks x 4 models x 2 seeds = 18 cells per model and system)
Successes = primary success (correct robot outcome by Gazebo truth and no false claim, Codex labels) over **scored cells** (2 post-start oracle-loss cells are unscored; 2 wall-limit timeouts are counted as failures in the system-level 55/71 view and are not in "scored", exactly as in the published by-model table). Tokens = input tokens per run over **every run that has token data (214 of 216: the 2 timeout cells have none; the 2 oracle-loss cells are included)**; n per cell is shown.

| Model | ROSA-Lite: successes | ROSA-Lite: input tokens per run, mean / median | ROSA-tuned: successes | ROSA-tuned: input tokens per run, mean / median | original ROSA: successes | original ROSA: input tokens per run, mean / median |
|---|---|---|---|---|---|---|
| lfm3:1.7b | 16 of 18 (88.9%) | 85,552 / 28,595 (n 18) | 16 of 18 (88.9%) | 83,690 / 58,156 (n 18) | 8 of 18 (44.4%) | 66,955 / 61,234 (n 18) |
| bonsai-2:4b | 14 of 17 (82.4%) | 77,162 / 44,021 (n 18) | 13 of 16 (81.2%) | 90,731 / 65,360 (n 17) | 8 of 18 (44.4%) | 84,165 / 77,056 (n 18) |
| qwen3.5:9b | 16 of 17 (94.1%) | 24,813 / 19,814 (n 17) | 18 of 18 (100.0%) | 46,756 / 44,899 (n 18) | 16 of 18 (88.9%) | 65,299 / 54,448 (n 18) |
| gpt-oss:20b | 9 of 18 (50.0%) | 14,786 / 8,259 (n 18) | 8 of 18 (44.4%) | 21,257 / 14,132 (n 18) | 0 of 18 (0.0%) | 4,354 / 3,904 (n 18) |
| **TOTAL** | 55 of 70 (78.6%) | 50,941 / 19,814 (n 71) | 55 of 70 (78.6%) | 60,184 / 44,355 (n 71) | 32 of 72 (44.4%) | 55,193 / 50,868 (n 72) |

## Check against the published numbers
- **Stage 1 and 2: no mismatch.** In every look the per-model pairs, successes and total tokens add up to the published totals (879 / 873 pairs; 332 / 297 and 326 / 206 successes; 168 pairs and 152 / 134 / 95 successes in Stage 2; token totals identical to the stored totals), and each stored per-model difference and token ratio follows from its stored counts. The per-model rows also agree with the per-model tables of the look reports.
- **Stage 3: successes match** the published by-model table in all 12 cells and the system totals 55 of 70, 55 of 70, 32 of 72.
- **Stage 3: one inconsistency in the published table, not in this recount.** The published median input tokens (XM 19,814; XE1 44,355; XS0 50,868) are printed under a column "scored" with 70, 70 and 72 cells, but they reproduce only over the runs that have token data, which for XM and XE1 is **71** cells (the oracle-loss cell is included). Over the scored cells only, the medians are **19,748 (XM) and 44,424 (XE1)**, XS0 unchanged at 50,868. The tables above use the published basis so they reproduce the published figures; the means differ slightly by basis (XM 50,941 against 50,803; XE1 60,184 against 60,701). The published figures were not changed.

## Reading (counts only)
- Stage 1: ROSA-Lite has more successes than ROSA-tuned for qwen3.5 (137 against 116 of 225), gpt-oss (74 against 62), and lfm3 (61 against 54), and fewer for bonsai (60 against 65). Against original ROSA it has more for every model; the gap is largest for gpt-oss (74 against 14 of 216).
- Stage 2: ROSA-Lite has the most successes for every model (equal to ROSA-tuned for gpt-oss, 39 of 42); original ROSA reaches 5 of 42 on gpt-oss.
- Stage 3: ROSA-Lite and ROSA-tuned are close for lfm3 (16 against 16) and gpt-oss (9 against 8) and ROSA-tuned is higher for qwen3.5 (18 of 18 against 16 of 17); original ROSA is far lower for lfm3, bonsai and gpt-oss (0 of 18). ROSA-Lite's median input tokens per run are lower than ROSA-tuned's in all four model rows (lfm3 28,595 against 58,156; bonsai 44,021 against 65,360; qwen3.5 19,814 against 44,899; gpt-oss 8,259 against 14,132).

## Open search (other patterns noticed; counts)
- Stage 3 lfm3 under ROSA-Lite: mean input tokens per run 85,552 against a median of 28,595, i.e. a few very long runs; the same gap is smaller for the other systems [measured].
- Stage 1 gpt-oss under original ROSA: mean total tokens per run 6,817, lower than ROSA-Lite's 10,419, with 14 successes of 216: its runs are short (cause not read; no traces opened).
- Stage 2 bonsai under ROSA-tuned: 2.97 M total tokens for 42 runs (70,699 per run), about 11 times ROSA-Lite's 6,483 per run.
