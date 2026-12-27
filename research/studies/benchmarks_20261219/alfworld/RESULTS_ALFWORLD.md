# ALFWorld results (text game, `valid_unseen`), 18 complete rounds = 108 games per system x model cell

Laptop, local Ollama models, seed 1, temperature 0.7, 40-step budget, one run per cell. Labels: [M] measured, [I] inferred.
Adapter and rules: [ALFWORLD_ADAPTER.md](ALFWORLD_ADAPTER.md) (frozen 2026-12-19; Correction 1 of 2026-12-20, `put` command). Data: `results/alfworld_main_18_rounds/` (`episodes.csv`, `tables.json`).
Raw traces (git-ignored): `research/_artifacts/runs/benchmarks_20261219/alfworld_main/`.

## What was run
- **Split and games [M]:** `valid_unseen` (134 games, ALFWorld's out-of-distribution evaluation split). The queue played games in the frozen order (`games_order.json`, 6 task types round-robin) and was **stopped by hand at the end of round 18 (Monday 2026-12-21 14:08)** because the deadline did not leave time for round 19. **108 of 134 games** (ranks 1 to 108); the same 108 games for every system and model. Because one task type has 17 games, the 108 contain 19, 18, 18, 18, 18, 17 games of the six types.
- **Episodes [M]:** 3 systems x 4 models x 108 games = **1,296 episodes**, 0 wall-limit timeouts, 0 pre-start failures. (First run of 85 episodes with a broken `put` command discarded, see below.)
- **Score:** the game's own `won` flag. A won game means the task was actually completed in the game.

## Success rate (wins of 432 per system; 108 per cell)
| System | **Wins** | Rate |
|---|---|---|
| XE1 (ROSA-tuned) | **90** | 20.8 % |
| XS0 (original ROSA) | **83** | 19.2 % |
| XM (ROSA-Lite) | **74** | 17.1 % |

| Model (324 episodes each) | Wins | Rate | XM / XE1 / XS0 wins (of 108 each) |
|---|---|---|---|
| qwen3.5:9b | 182 | 56.2 % | 56 / 65 / 61 |
| bonsai-2:4b | 58 | 17.9 % | 16 / 21 / 21 |
| lfm3:1.7b | 7 | 2.2 % | 2 / 4 / 1 |
| gpt-oss:20b | 0 | 0 % | 0 / 0 / 0 |

**Differences between systems are not established [M].** Paired by game and model, XM vs XE1: XM won 33 episodes that XE1 lost, XE1 won 49 that XM lost (exact sign test p = 0.10); XM vs XS0: 35 vs 44 (p = 0.37); XE1 vs XS0: 37 vs 30 (p = 0.46). One seed, uncorrected tests. The ordering XE1 > XS0 > XM is consistent across qwen3.5 and bonsai, but it is within what chance could produce. **No ranking is claimed, and ROSA-Lite did not show an advantage on this benchmark.**
By task type, wins per system (XM / XE1 / XS0): look-at-in-light 11/9/7 of 72; pick-and-place 22/27/29 of 76; clean 10/14/10 of 72; cool 13/17/11 of 72; heat 11/13/12 of 72; two-objects 7/10/14 of 68.

## Cost [M] (all 432 episodes per system)
| | Input tokens (total) | Generated tokens (total) | Input per episode | Input per win | Mean steps | Mean seconds |
|---|---|---|---|---|---|---|
| XM | 31.3 M | 0.98 M | 72 k | 422 k | 17.3 | 66 |
| XE1 | 71.7 M | 1.12 M | 166 k | 797 k | 16.6 | 87 |
| XS0 | 53.4 M | 0.90 M | 124 k | 644 k | 12.4 | 77 |
XM uses about 40 to 55 % fewer input tokens (the short menu: 12 tools instead of about 60). Its success rate is not higher; so on this benchmark the saving is real and the accuracy gain is absent.

## What went wrong in the episodes [M]
- **Errors that ended an episode:** XS0 90 (34 `go_to` argument validation errors, 31 `ros2_node_list(blacklist=...)` validation errors, 14 tool-call XML parse errors); XM 33; XE1 25. gpt-oss:20b accounts for 64 of the 148 errors and wins nothing: it usually stops after 2 to 6 steps.
- **XM's finish tool:** used in 184 of 432 episodes; the rest ended with plain text.
- **Step budget:** used up without a win in XM 44, XE1 50, XS0 38 episodes. The longest tasks need up to about 32 expert steps, so 40 is tight [I].
- **Name rewrite [M]:** 184 `namefix` events in XM, **0 changed anything**. Inert, as predicted in NAME_REWRITE_RULE.md.

## Problems and corrections (full record)
1. **`put` command bug (fixed, first run discarded).** The `put` tool sent `put X in/on Y`; this game version only accepts `move X to Y`. Found when 85 episodes produced 0 wins; verified by replaying the game's expert plans. Only the command string changed; 6 of 6 expert plans (one per task type) now win through the actual tools. The 85 invalid episodes are kept in `alfworld_main_INVALID_put_command_bug_20261220/`. See ALFWORLD_ADAPTER.md section 6.
2. **Machine suspension [M]:** the laptop was suspended for about 4.4 hours on 2026-12-20 (09:19 to 13:45). One episode (`XE1_r020_lfm3-1_7b`) shows a `ReadTimeout` caused by it and is counted as not won; the others were not affected.
3. **Partial last round.** The queue was stopped inside round 19 (rank 109 onward); those episodes are not used (not complete for all 12 cells). No result file was written for them.

## Limits
Local small models, one seed, no few-shot examples, 40-step budget, 108 of 134 games: **not comparable with published ALFWorld numbers** (ReAct etc.). It measures how these three systems behave with the same tools, not ALFWorld state of the art.

## Open search (other patterns noticed; counts, unfiltered)
- qwen3.5:9b is the only model that does well (182 of 324); gpt-oss:20b never wins (0 of 324) and ends after 4.3 steps on average [M].
- XS0 stops after 12.4 steps on average against 16 to 17 for the others, mostly through the stock executor ending on a validation error (90 episodes) [M].
- XM wins more of "look at object under a lamp" (11 vs 9 vs 7) but fewer of "pick two objects" (7 vs 10 vs 14); these are small counts and were not tested [M, I].
