# ALFWorld adapter (written and FROZEN 2026-12-19 before any ALFWorld model run; see FREEZE.sha256)

Decisions: [../DECISIONS.md](../DECISIONS.md) (items 3 and 4). Nothing below may change after the first ALFWorld model episode.
A change needs a new dated section and its results are then reported separately.

## 1. The benchmark, as published
ALFWorld (Shridhar et al., ICLR 2021), text game version (`alfworld==0.4.2`, TextWorld backend, ALFRED game files `json_2.1.1` + `tw-pddl`).
The game decides what each command does and whether the task is won (`won` flag of the game). Installed in its own environment
`alfworld/.venv-alfworld` and reached through `alfworld_server.py` (JSON lines over a pipe), so the agents' project environment is not changed.
No game rule, reward, object name or observation text is edited.

**Split:** `valid_unseen` = ALFWorld's `eval_out_of_distribution`, 134 games (the evaluation split used by ReAct-style papers). Game order: `games_order.json`
(seed 20261219, shuffled inside each of the 6 task types, then round-robin over types, so every 6 games contain one of each type). All systems and all
models play the same games in that order, as many as fit before the deadline. Reported numbers use only game rounds that all 12 system x model cells finished.
`valid_seen` and `train` are not used.

**Step budget:** 40 environment steps per game (a step = one action sent to the game, valid or not). It equals the agents' loop limit of 40 model requests
(`run_pilot.MAX_ITERATIONS`) used in every earlier study. The usual ALFWorld limit is 50 (ReAct) or 35 (AgentBench); 40 is an engineering choice
for time and is the same for every system. The episode ends at the game's own `done`, at 40 steps, or when the agent finishes.

## 2. How ALFWorld actions become tools
The agents act step by step, so each ALFWorld command template becomes one tool. The tool builds the exact command string of the template, sends it to the game,
and returns the game's observation text unchanged. No argument is repaired (no lower-casing, no spelling or number repair): a wrong name gets the game's own answer
(`Nothing happens.`).

| Tool | Arguments | Command sent to the game |
|---|---|---|
| `go_to` | `receptacle` | `go to <receptacle>` |
| `open_receptacle` | `receptacle` | `open <receptacle>` |
| `close_receptacle` | `receptacle` | `close <receptacle>` |
| `take` | `obj`, `receptacle` | `take <obj> from <receptacle>` |
| `put` | `obj`, `receptacle` | `move <obj> to <receptacle>` (corrected 2026-12-20, see section 6; first version said `put <obj> in/on <receptacle>`) |
| `use` | `obj` | `use <obj>` |
| `clean` | `obj`, `receptacle` | `clean <obj> with <receptacle>` |
| `heat` | `obj`, `receptacle` | `heat <obj> with <receptacle>` |
| `cool` | `obj`, `receptacle` | `cool <obj> with <receptacle>` |
| `examine` | `obj` | `examine <obj>` |
| `look` | none | `look` |
| `inventory` | none | `inventory` |

Tool descriptions are short and only describe the command (for example "Go to a receptacle such as 'desk 1'. Returns what the robot sees there.").
The task request given to every system is the game's own opening text (room description and "Your task is to: ..."), nothing added.
The tool results are the game's observation text. Two adapter facts, identical for all systems: (i) after the game reports `done`, the tool result is the
observation followed by `Episode finished.` and any later call returns `Episode is over.`; (ii) after step 40 every action tool returns `Step budget used up.`
Scoring uses only the game's `won` flag (primary), plus steps used, number of `Nothing happens.` answers, tokens and requests.

## 3. The systems and the four ROSA-Lite parts (one general rule each)
XM = ROSA-Lite, XE1 = ROSA-tuned, XS0 = original ROSA, built from the same arm classes as in the RoboEval study (`task_pool_20261212/step_a/roboeval_arms.py`),
unmodified, with the ALFWorld tools above added in place of the RoboEval tools. All three get exactly the same 12 ALFWorld tools (same names, schemas, descriptions, code).

| ROSA-Lite part | The ONE general rule (benchmark-independent) | What it does here | Used by |
|---|---|---|---|
| Short tool menu | *Offer the agent only the tools that belong to the task domain, plus the finish tool.* | XM's menu = the 12 ALFWorld tools + `final_answer`. The ROS read tools that XM keeps in the RoboEval study have no function in ALFWorld and are not offered. XE1 and XS0 keep their own 47 stock ROS tools next to the 12 ALFWorld tools, as those systems are defined (they are blocked from acting: stock write tools stay blocked). | XM only |
| Structured finish | *The agent ends by calling an explicit finish tool that carries its result as a JSON object, not by plain text.* | XM must end with `final_answer` and any non-empty JSON object (the game, not the object, decides success). XE1 and XS0 end by plain text, as defined. The game's own `done` also ends the episode for everyone. | XM only |
| Errors as text | *A failed tool call is returned to the agent as plain text; it never ends the episode.* | Our tools never raise: every game answer is text. For a call that fails argument validation (wrong type, missing field) XM and XE1 return the validation message as text; XS0 keeps the stock executor behaviour (no handler), as in the RoboEval study. | XM, XE1 |
| Name rewrite | *A short, unambiguous ending of a full name seen in this episode is completed to that full name* (unchanged `namefix_rule.py`). | Nothing to match on: see [../NAME_REWRITE_RULE.md](../NAME_REWRITE_RULE.md) (names like `apple 1` are not name-like, the ledger of `/`-led names is empty). The code runs; it cannot fire. Reported as inert, not forced. | XM only |

No per-task rules, no word lists, no name mappings, no prompt text about ALFWorld strategy (no examples, no "look in every drawer" hints) is added to any system.
Prompts of XM, XE1, XS0 are the unchanged arm prompts of the earlier studies; the ALFWorld tools are the only difference to the RoboEval setup.

## 4. Models, settings, run order (same as the RoboEval study)
Models: lfm3:1.7b, qwen3.5:9b, gpt-oss:20b, bonsai-2:4b (local Ollama, Windows host `172.30.80.1:11434`). Temperature 0.7, seed 1, `num_ctx` 65,536, `num_predict` 4,096,
40 loop iterations, episode wall limit 900 s (a killed episode counts as not won). One episode at a time. Order: rounds of 6 games (one per task type); inside a
round model-major (one warm-up per model per round), inside a model game by game, inside a game the three systems in a seeded random order.
Stop: the deadline (results needed Monday 2026-12-21 18:00 Taiwan time); no result-dependent stop rule.

## 5. Protocol differences from published ALFWorld agents (must stay attached to any number)
1. The agents are tool-calling LLM agents with their own system prompts; no few-shot ReAct examples are given, so the numbers are not comparable with published ReAct/Reflexion figures.
2. Budget 40 steps, 900 s wall limit, one seed, small local models, a subset of the 134 games.
3. The ROSA prompts talk about ROS robots; they are unchanged on purpose.
4. XS0/XE1 carry 47 ROS tools that do nothing useful here; that is part of what those systems are.

## 6. Correction 1, 2026-12-20 (setup bug, found before any valid result)
**What happened.** The first main run (2026-12-20 00:54 to 03:40, 85 episodes, 0 wins) was stopped after I replayed the game's own expert plans through my server
(`verify_won_flag.py`): this game version accepts `move <obj> to <receptacle>` for placing; `put <obj> in/on <receptacle>` always answers `Nothing happens.`
So the `put` tool could never place anything and no put-type game could be won. **Those 85 episodes are invalid** and are not used for any number; they are kept
unchanged in `research/_artifacts/runs/benchmarks_20261219/alfworld_main_INVALID_put_command_bug_20261220/`.
**Fix.** Only the command string of the `put` tool changed (`alfworld_tools.py`, `TOOL_TABLE`). Tool name, arguments and description are unchanged; all other templates were checked against the
game's expert plans and admissible commands (`verify_templates.py`: all match). `verify_tools_end_to_end.py` replays the expert plan of the first 6 games (one per task type) through the
actual tools of `AlfworldToolKit`: **6 of 6 won**. No rule of section 3, no prompt, no system, no budget changed. The games_order.json and plan_alfworld.json are unchanged; the main run restarts from game 1.
Setup lesson: every command template is now verified against the game itself before any run (the earlier 9-episode smoke test checked only that the pipeline runs, not that actions are accepted).
Note on the budget: the expert plans of the first six games have 7 to 32 steps, so the 40-step budget is tight for the longest task types (cool, heat); it is kept as frozen.
