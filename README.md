# ROSA-Lite

ROSA-Lite helps small language models that run on your own computer work with robots.
It is a thin layer around [NASA/JPL ROSA](https://github.com/nasa-jpl/rosa), the Robot Operating System Agent, which lets a language model inspect and operate a ROS system by calling tools.
ROSA-Lite does not train or change the model. It only changes how the model and the tools talk to each other.

**Main result:** on 76 held-out ROS questions with four small local models, ROSA-Lite used 0.62 times the tokens of a tuned version of ROSA and was not less correct.
**Main limit:** on two outside benchmarks it also used fewer tokens, but it was **not** more accurate.
**How we tested:** [the tasks of Stages 1 to 3, with practice examples](TASKS.md).

![ROSA-Lite in one picture: a short tool menu, errors returned as text, a structured finish and a name rewrite around the normal ROSA loop](docs/figures/rosa_lite_overview.png)

**Authors:** Levinson, Marvel Aiken and Carlene Amelya. **Advisor:** Prof. Naeem Ul Islam.
International Bachelor Program in Informatics, Yuan Ze University, Taiwan.

This is a student research project. It is **not affiliated with, or endorsed by, NASA or JPL**.

The branch [`rosa-lite`](https://github.com/Lelevinson/rosa-research/tree/rosa-lite) keeps the version that belongs to our report.

## Demo videos

| ROSA-Lite research demo | Robot arm demo |
|---|---|
| [![Watch the ROSA-Lite research demo](https://img.youtube.com/vi/hk1-FF1vwhE/hqdefault.jpg)](https://youtu.be/hk1-FF1vwhE) | [![Watch the robot arm demo](https://img.youtube.com/vi/OlloR9GDOB4/hqdefault.jpg)](https://youtu.be/OlloR9GDOB4) |
| The same task and the same local model with ROSA-Lite, ROSA-tuned and original ROSA, step by step. | A domain-specific version by Marvel Aiken: a simulated robot arm picks up and stacks blocks. |

Both videos are illustrations from simulation. They are not part of the measured results below.

## The four parts

1. **Short tool menu.** The model sees 12 tools that only read, plus one finish tool, instead of ROSA's 47 tools.
2. **Errors as text.** A failed or wrong tool call does not end the run. The model gets the error as text and can correct itself.
3. **Structured finish.** The model ends by calling `final_answer` with a JSON object.
4. **Name rewrite.** If the model answers `camera` and has seen exactly one matching full name, `/lab/camera`, the full name is filled in.

ROSA-Lite also changes the sentences in ROSA's prompt that forbid several tool calls at once and demand listing first.

## What was compared

| Name here | What it is | Short names in the code |
|---|---|---|
| **ROSA-Lite** | the method | `M`, `EX-M`, `XM` |
| **ROSA-tuned** | ROSA with the better prompt and errors as text, but all 47 tools | `E1`, `XE1` |
| **Original ROSA** | ROSA with its own prompt and settings | `S0`, `XS0` |
| **MetaTool port** | our own port of a published planning tool into ROSA; not the original system | `MT` |
| Three variants | ROSA-Lite with one part removed | `NO_MENU`, `NO_FINISH`, `NO_ERRORTEXT` |

A fifth baseline, Forge, was planned. Its adapter is here, but its evaluation runs were never made.
Models: `lfm3:1.7b`, `bonsai-2:4b`, `qwen3.5:9b` and `gpt-oss:20b`, run locally with Ollama 0.40.17.

## Results

"Difference" is ROSA-Lite minus the other system, in percentage points, with a 95% range. A token ratio below 1 means that ROSA-Lite used fewer tokens in total. If the range of a difference includes 0, no difference is shown.

| Test | ROSA-Lite against | Solved | Difference | Token ratio |
|---|---|---|---|---|
| Stage 1: 76 ROS questions, lab computer | ROSA-tuned | 332 / 297 of 879 | +4.0 (+0.2 to +7.8) | 0.62 (0.56 to 0.68) |
| Stage 1, repeated on a laptop | ROSA-tuned | 333 / 280 of 889 | +6.0 (+2.7 to +9.3) | 0.67 (0.60 to 0.74) |
| Stage 1, lab computer | original ROSA | 326 / 206 of 873 | +13.7 (+9.4 to +18.3) | 0.76 (0.68 to 0.85) |
| Stage 1, lab computer | MetaTool port | 329 / 179 of 879 | +17.1 (+12.5 to +21.8) | 0.72 (0.62 to 0.82) |
| Stage 1, three further models, lab computer | ROSA-tuned | 153 / 102 of 661 | +7.7 (+4.6 to +11.0) | 0.60 (0.50 to 0.71) |
| Stage 2: turning a simulated turtle, 14 tasks | ROSA-tuned | 152 / 134 of 168 | +10.7 (+4.8 to +17.3) | 0.20 (0.15 to 0.30) |
| Stage 2 | original ROSA | 152 / 95 of 168 | +33.9 (+28.0 to +39.3) | 0.27 (0.22 to 0.34) |
| Stage 3: driving a simulated robot (Nav2), 9 tasks | ROSA-tuned | 54 / 55 of 70 | -1.4 (-13.0 to +8.7) | 0.85 (0.60 to 1.19) |
| Stage 3 | original ROSA | 54 / 32 of 70 | +31.4 (+17.9 to +43.7) | 0.95 (0.67 to 1.28) |
| RoboEval, 21 development tasks | ROSA-tuned | 19 / 15 of 84 | +4.8 (-4.8 to +14.3) | 0.67 (0.46 to 1.04) |
| RoboEval | original ROSA | 19 / 18 of 84 | +1.2 (-7.1 to +11.9) | 0.61 (0.43 to 0.88) |
| ALFWorld, 108 household games | ROSA-tuned | 74 / 90 of 432 | **-3.7** (-7.9 to +0.2) | 0.44 (0.40 to 0.48) |
| ALFWorld | original ROSA | 74 / 83 of 432 | **-2.1** (-6.0 to +1.9) | 0.59 (0.53 to 0.66) |

What the tasks of Stages 1 to 3 are, who made them and what counts as solved: [TASKS.md](TASKS.md).

The test fixed in advance was the first row: not more than 5 points worse, and fewer than 0.80 times the tokens. It passed on both computers.

### Results that speak against ROSA-Lite
- **No accuracy gain on outside benchmarks.** On ALFWorld it won fewer games than both other systems. The ranges include 0.
- **The gain in Stage 1 comes mostly from runs that did not end normally** (step or time limit, unreadable tool call, or no answer). Without the pairs that contain such a run, the difference to ROSA-tuned is +0.3 points (lab) and +2.4 (laptop), and both ranges include 0. The token saving stays.
- **The short menu costs correctness.** With all 47 tools, 2.7 points more answers were right (range -0.8 to +6.1), at about 1.46 times the tokens. Counting only pairs in which both runs ended normally, it is 4.3 points (range +0.8 to +7.9). The menu hurt three of the four models by 5 to 7 points each and helped only `gpt-oss:20b` (+8.4).
- **Errors as text costs tokens.** It adds 4.4 points (range +1.5 to +7.3) but needs 1.46 times the tokens, because runs go on that would have ended. Counting only runs that ended normally, no gain is shown (-0.8, range -3.6 to +2.0). The structured finish adds 3.4 points (range +0.8 to +6.0), or 2.0 points with a range that includes 0 on the same count.
- **The name rewrite rarely acts.** In the lab it changed 6 answers and no result.
- **Small models stay unreliable.** Even with ROSA-Lite only 37.8% of the Stage 1 answers were right and supported by what the model had read.
- **Per model the picture differs.** In the lab, Bonsai was 2.3 points worse with ROSA-Lite than with ROSA-tuned.
- In Stage 2, ROSA-Lite claimed twice that the turtle had arrived when it had not. The other systems never did.

### Known set-up faults
We found these after the runs. They are in **all** results above and are not repaired.
1. `gpt-oss:20b` kept thinking at the level "low" although thinking was switched off, and its thinking text was thrown away between steps. (The level is inferred for these runs, because it was not logged.)
2. Tool results came back without the name of the tool.
3. Eleven optional tool arguments reached the models without their type.
4. A tool call that the model server could not read ended the run.

The faults were the same for every system. Their effect was not: a wrongly typed argument ends a run of original ROSA, the MetaTool port and the variant without errors as text, while ROSA-Lite and ROSA-tuned return the error to the model. **Part of the gap to original ROSA may come from this.** How much is not known. In particular, the 0 of 324 games won by `gpt-oss:20b` on ALFWorld must not be read as its real ability. Details: [fault check](research/results/STAGES_1_TO_3_FAULT_CHECK.md).

### Other limits
Everything ran in simulation, with no real robot. The team made both the method and the tasks of Stages 1 to 3. The held-out tasks and the Stage 3 labels were written by an AI agent, and we have no record of a person checking them. Each outside benchmark was run once per task.

## Folders

The folder names carry dates and stay as they were, because the study code and its hash lists refer to them. All study folders are in `research/studies/`.

| Folder | What is in it |
|---|---|
| `src/rosa/`, `tests/` | ROSA 1.0.10 from NASA/JPL and its tests |
| `examples/` | a small example |
| `research/results/` | where to find each number, hash lists and a checker, the fault check, what was left out |
| `exam_arms_20261121/` | **start here:** ROSA-Lite, its three variants, the MetaTool port and the Forge adapter |
| `small_model_harness_20261115/`, `steady_loop_ablation_20261117/`, `name_fix_applied_20261117/`, `build_round1_20261115/` | the parts that ROSA-Lite is made of: menu, finish, error handling, name rewrite |
| `fairness_errors_as_text_20261117/`, `s0_dev_20261116/` | ROSA-tuned; original ROSA |
| `residual_failures_20261115/` | the scorer of Stage 1 |
| `final_exam_draft_20261118/` | Stage 1: success rule, run queue, analysis, hash records |
| `exam_actions_20261121/`, `stage2_analysis_20261124/`, `stage23_plan_20261123/`, `action_*/` | Stage 2: run code, judge, analysis |
| `stage3_nav2_20261124/` | Stage 3: only the simulated world, the Nav2 settings, the run queue and the hash records |
| `analysis_rev3_20261124/` to `analysis_rev5_20261126/` | later versions of the Stage 1 analysis |
| `stage1_*_look_*/`, `stage2_lab_look_20261124/` | total results of Stages 1 and 2 |
| `unified_results_20261222/` | all results in one table, and results per model |
| `benchmarks_20261219/` | RoboEval and ALFWorld: adapters, plans, results |
| `task_pool_20261212/` | the RoboEval tools and the three systems with them |
| the other folders | helper code that the ones above import |

## Installation

You need Ubuntu 24.04, ROS 2 Jazzy, Python 3.12 and [uv](https://docs.astral.sh/uv/). [Ollama](https://ollama.com) is needed only for runs with a real model.

```bash
git clone https://github.com/Lelevinson/rosa-research.git
cd rosa-research
source /opt/ros/jazzy/setup.bash
uv sync --python /usr/bin/python3
```

## A small example

**Without a GPU or a model.** A scripted model makes a wrong call, corrects it and answers with a short name. The three ROS nodes are made up. This shows how the systems behave, not how good a model is.

```bash
uv run python examples/rosa_lite_example.py                     # ROSA-Lite: error as text, then the name is completed
uv run python examples/rosa_lite_example.py --system tuned      # ROSA-tuned: 47 tools, the short name stays
uv run python examples/rosa_lite_example.py --system original   # original ROSA: the wrong call ends the run
```

**With a real model.** Start a ROS 2 program and Ollama, then ask a question. The example can only read from ROS.

```bash
ros2 run turtlesim turtlesim_node                               # in another terminal
ollama pull qwen3.5:9b
export ROSA_OLLAMA_URL=http://localhost:11434
uv run python examples/rosa_lite_example.py --model qwen3.5:9b --question "Which nodes are running? Return JSON with key nodes."
```

Always set `ROSA_OLLAMA_URL`. The study code otherwise uses the address of our own test computer.

## What can be reproduced

| | |
|---|---|
| **Yes** | Read and run all compared systems. Check the released files against the fixed hashes: `python3 research/results/check_hashes.py`. Recompute the RoboEval and ALFWorld counts from the result tables. |
| **With extra set-up** | New ALFWorld runs. Install [ALFWorld](https://github.com/alfworld/alfworld) 0.4.2 and its game files in their own environment, as described in the [adapter notes](research/studies/benchmarks_20261219/alfworld/ALFWORLD_ADAPTER.md). |
| **No: Stage 1** | It needs the private tasks. Their texts, answers and per-task results, and the code that connects the run to them, are not published, because the tests will be repeated. |
| **No: Stages 2 and 3** | They need private tasks too. For Stage 3 the run, judge and scoring code is also left out for now, because it would show what the tasks are like. `stack_world.py`, which starts the simulated world, is here, but one path in it points to our computer and must be changed. |
| **No: RoboEval** | **The RoboEval code can be read but not run.** Part of our adapter would reveal tasks that we keep sealed. |

Language models answer differently from run to run, so new runs will not give identical numbers. [What was left out and why](research/results/LEFT_OUT.md).

**Tested for this release, without a GPU:** the installation on Ubuntu 24.04 with ROS 2 Jazzy, the example with the scripted model for all three systems, the hash check, and the test suites. **Not tested:** the example with a real model, any run of Stages 1 to 3 or of the two benchmarks from this copy, and an installation on a fresh computer.

### Tests that fail in this copy
We ran 17 study test folders and ROSA's own tests. **Ten tests fail.** None of them points to a fault in the released methods:
- **Nine need files that are not published.** Three in `exam_arms_20261121/tests` read a saved run. Six in `exam_actions_20261121/tests` read lab scripts, a run book or private-task code.
- **One in `final_exam_draft_20261118/exam_queue/tests_rev2` is out of date.** It compares with the first version of the run queue, which the second version has replaced.

All other tests pass, except the ROS 1 tests and a few others that are skipped. [Details](research/results/TESTS.md).

## Outside benchmarks

We link to the benchmarks and do not copy them.
- **RoboEval** (Hu et al.), from [ut-amrl/codebotler](https://github.com/ut-amrl/codebotler), commit `26d202a`. BSD 3-Clause licence with a machine learning restriction: its contents may not be used as training data. The [licence text](research/studies/task_pool_20261212/hybrid/vendor_roboeval/LICENSE) is included.
- **ALFWorld** (Shridhar et al.), from [alfworld/alfworld](https://github.com/alfworld/alfworld), MIT licence.

## Credit and licence

ROSA was made by NASA's Jet Propulsion Laboratory: [nasa-jpl/rosa](https://github.com/nasa-jpl/rosa). `src/rosa/` and `tests/` come from its version 1.0.10, and their copyright notices are kept.
This repository uses the same [Apache License 2.0](LICENSE). The licences of the benchmarks apply to the benchmarks.
