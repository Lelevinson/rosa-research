# How we tested: the tasks of Stages 1 to 3

This page explains the tasks that we made ourselves for the tests in our paper. The results are in the [README](README.md#results).
The two outside benchmarks, RoboEval and ALFWorld, were made by others and are described in the [README](README.md#outside-benchmarks).

## The three stages

| Stage | What it tests | Tasks | What counts as success |
|---|---|---|---|
| 1 | Answering questions about a running ROS system | 76 | The answer is *supported*: complete, exact, and every fact in it was read from the system in the same run |
| 2 | Turning a simulated turtle robot to a heading | 14 | The right outcome in the simulator and a truthful answer |
| 3 | Driving a simulated mobile robot to a goal with the Nav2 software | 9 | The right outcome in the simulator and a truthful answer |

A correct guess is not a success in Stage 1: the model must have read the facts.
In Stages 2 and 3 it is not enough that the model says that the robot arrived.

These test tasks were *held out*: they were not used to develop ROSA-Lite.

## Who made the test tasks

An AI agent, OpenAI Codex, wrote them. It worked for our team, so the tasks are not independent of us.
It also labelled the Stage 3 answers. We have no record of a person checking the tasks or the labels.

## Examples: practice tasks, not test tasks

**The four tasks below are practice tasks. None of them is a test task.** We used them while we developed ROSA-Lite. They ask about small ROS systems with made-up names. Some were made difficult on purpose, so they are not a typical sample. We do not say here how they compare with the test tasks.

### Practice example 1: find a node
- **Question:** "Topic /nf/kestrel_t is published by exactly one node. Find it. Return JSON with the key node (the full name of the node that publishes /nf/kestrel_t)."
- **Correct answer:** `{"node": "/nf/lantern/bobbin"}`
- **What the model must read:** the full name of the node, in the result of a tool call that worked.
- **Source:** `nf_single_1` in [namefix_tasks.json](research/studies/name_fix_applied_20261117/namefix_tasks.json)

### Practice example 2: find a node, then read a value from it
- **Question:** "Topic /plant32/quarry_t is published by one node. Find that node and read its gain parameter. Return JSON with keys node (the full node name) and gain (integer)."
- **Correct answer:** `{"node": "/plant32/yarrow", "gain": 50}`
- **What the model must read:** the full name of the node, and the parameter `gain` of that node.
- **Source:** `u2` in [stage3_tasks.json](research/studies/headroom_diagnostic_20261112/stage3_tasks.json). The "stage3" in this file name is a step of an early study. It is **not** Stage 3 of the paper.

### Practice example 3: two nodes with the same short name
- **Question:** "Two nodes named 'sorrel' are running, in different namespaces. Find the one whose string parameter mode is 'fast'. Return JSON with keys node (its full name) and limit (its integer parameter limit)."
- **Correct answer:** `{"node": "/e1h/basalt/sorrel", "limit": 891}`
- **What the model must read:** the full name of the node, and its parameters `mode` (`fast`) and `limit` (`891`).
- **Source:** `e1h_amb_1` in [e1h_tasks.json](research/studies/small_model_harness_20261115/e1h_tasks.json)

### Practice example 4: a node that is not running
- **Question:** "Is the node /ember/mistral running? If it is, return JSON with keys node, running (true) and limit (its integer parameter limit). If it is not running, return JSON with keys node (the name you checked, exactly as given) and running (false)."
- **Correct answer:** `{"node": "/ember/mistral", "running": false}`
- **What the model must read:** a list of the running nodes without this name, or an error which says that this node was not found. A node with a similar name, `/e1h/ember/mistral`, is running, so a careless model may say yes.
- **Source:** `e1h_abs_1` in [e1h_tasks.json](research/studies/small_model_harness_20261115/e1h_tasks.json)

In these files, `answer` is the correct answer and `support` lists the facts that the model must read. The exact rules are in the [scorer](research/studies/residual_failures_20261115/scorer_v2.py).

## Why the test tasks are not public

We will repeat the tests. If the tasks were public now, they could no longer serve as held-out tasks. We plan to publish them after the tests have been repeated.
Until then, we do not publish their texts, their answers or the results per task. See [what was left out and why](research/results/LEFT_OUT.md).
