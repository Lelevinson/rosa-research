# Did the set-up faults of the two benchmarks also apply to Stages 1 to 3? (2026-12-27, Claude Opus 5.6)
**Yes. All five were present in all three stages**, because every stage used the same frozen file to talk to the models. They were the same for all systems, except that a wrong argument (d) and, in Stage 2, an unreadable first reply (e) have different consequences. How results would change is not estimated here.

Read-only check: frozen code, version records, public development traces, published totals. No sealed task, held-out trace or round 1 result was opened, and nothing was sent to a model. **[V]** verified, **[I]** inferred.

## What each stage used
| | Stage 1 (laptop, lab) | Stage 2 (lab) | Stage 3 (laptop) |
|---|---|---|---|
| Model layer `run_pilot.py` (`d08fd6a6…`) and `run_stage1.py` (`6dc86b3a…`) | same hash in the freeze [V] | same [V] | same [V] |
| `uv.lock` (`dbd8cb6d…`): `langchain-ollama` 0.3.10, `ollama` client 0.6.3 | same [V] | same [V] | same [V] |
| Ollama server 0.40.17 and the files of the four models | same [V] | same [V] | same [V] |

The benchmarks used the same model layer. On the lab the libraries were installed from this lock file (`uv sync --frozen`, set-up log); I did not look at the installed packages there [I].

## Answers
| Fault | Stage 1 | Stage 2 | Stage 3 | Equal for all systems? | Models |
|---|---|---|---|---|---|
| (a) GPT-OSS kept thinking although "off" was requested; really used: **"low"** | yes | yes | yes | yes | GPT-OSS |
| (b) its thinking text was thrown away between steps | yes | yes | yes | yes | GPT-OSS |
| (c) tool results came back without the tool's name | yes | yes | yes | yes | sent to all four; effect seen only in GPT-OSS's prompt |
| (d) 11 optional arguments lost their type in the tool descriptions | yes | yes | yes | descriptions yes, **consequences no** | all four; run-ending mostly GPT-OSS |
| (e) an unreadable tool call ended the run | yes | yes | yes | yes, but see Stage 2 | all four possible; seen in Bonsai, LFM3, GPT-OSS |

"All systems" means ROSA-Lite, ROSA-tuned and original ROSA; in Stage 1 also the MetaTool port and the three ablations (no short menu, no finish tool, no errors as text).

## Evidence
- **(a)** The code sends `think = false` for every model [V]. Server 0.40.17 turns this into "Reasoning: low" for this model file [V, phase A, laptop]; the same on the lab [I: same version and file]. Hidden tokens of GPT-OSS per silent reply, median: 33 in the Stage 1 rehearsal, 30 in the Stage 3 development runs [V]. "Low" was not logged run by run, so it is inferred for the exam runs.
- **(b)** The library drops thinking text when "off" is requested [V]. It is in none of 202 replies of the rehearsal and none of 1,164 replies of the Stage 3 development runs [V].
- **(c)** The library's own converter, run on saved chats: 0 of 181 (rehearsal) and 0 of 1,071 (Stage 3 development) tool results carry a name [V]. GPT-OSS's prompt then shows an empty name [V, phase A]. Whether the other models' prompts would show it was not checked.
- **(d)** The client removes the type of the same 11 arguments, in 6 tools, in every menu (12 to 49 tools) [V: traces, or menus built offline for the MetaTool port and original ROSA in Stage 1; Stage 2 from its code]. What follows a wrong argument differs [V, code]:
  - *the run ends:* original ROSA, MetaTool port, ablation without errors as text;
  - *the model gets the error as text and goes on:* ROSA-Lite, ROSA-tuned, the other two ablations.

  In the Stage 3 development runs, 14 of 15 GPT-OSS runs of original ROSA ended on `ros2_node_list(blacklist)`, one of these 11 arguments, and none of ROSA-Lite or ROSA-tuned [V]. Published real runs show the same kind of ending: Stage 2, 35 of 42 GPT-OSS runs of original ROSA (tool not named); Stage 3, 18 runs of original ROSA on `ros2_node_list` [V]. That the lost type caused them is likely, not shown: phase A replayed 10 such requests, and 4 went wrong again without the type, 0 with it.
- **(e)** No system catches it and nothing was asked again within a run [V]. Development runs: 0 of 48 (rehearsal), 1 of 200 and 3 of 160 (17 November, older server), 2 of 180 (Stage 3) [V]. The queues count it differently [V, code]:
  - *Stage 1:* kept as "backend error" and counted as not solved.
  - *Stage 2:* the same, except that an unreadable **first** reply counts as "no request made" and the run is repeated.
  - *Stage 3:* kept, never repeated.

  Published totals: Stage 2, 3 "backend errors", all original ROSA; Stage 3, 6 server errors (ROSA-Lite 1, ROSA-tuned 3, original 2); Stage 1 laptop, 33 "backend errors" over both systems [V]. These classes can also hold other server errors, so the exact number of unreadable calls is **cannot tell**. The same holds for how many first replies Stage 2 repeated.

## Sentences the paper could use
> In all stages and in both benchmarks, `gpt-oss:20b` ran at its lowest thinking level ("low") because the server does not switch thinking off for it; its thinking text was neither recorded nor passed on to the next step, and tool results were returned without the tool's name, identically for every compared system.

> Optional tool arguments also reached the models without their type, identically for every system; a wrongly typed argument ends a run of original ROSA and of the MetaTool port, while ROSA-Lite and ROSA-tuned return the error to the model, so part of the gap to original ROSA with `gpt-oss:20b` may come from this interface fault. A tool call the server could not read ended the run in every system.

## Limits
- The held-out runs themselves were not opened. "Yes" rests on identical frozen code and versions, and on development runs with that code.
- Not covered: the Forge adapter (its own client) and the three extra models of Stage 1. The extra models used the same layer, so (c), (d) and (e) apply to them [I]; their thinking was not checked.
- Stage 1's skipped runs ("two attempts reached the model") are **not** explained by (e): such a run is kept as a failure [V]. Their cause was never examined.
- The development runs of 17 November used server 0.40.16. GPT-OSS's hidden text was longer there (median 113 to 167 tokens per silent reply), so its real thinking level may have been another one [I]. Do not mix those numbers with the stages.

## Open search
- In a few silent replies LFM3 also shows many unexplained tokens (up to 1,223 in the Stage 3 development runs, 1,926 on 17 November); not looked into.
- Two Stage 3 development runs ended on a 90-second timeout at the first request (LFM3 and GPT-OSS, both ROSA-Lite).
- The Stage 2 report left the cause of the 35 endings open; fault (d) is a candidate.
