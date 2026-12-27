# Task C: the name-rewrite rule in plain words, and whether it can apply to ALFWorld or RoboEval

Source: `research/studies/name_fix_applied_20261117/namefix_rule.py` (`RULE_NAME = "name-rewrite-v2 (collision-safe), 2026-11-17"`),
helpers in `research/studies/build_round1_20261115/answer_gate.py`, called from `exam_arms_20261121/exam_arms.py` (`ExamArm.final_answer_tool`).
Not changed by this task.

## The rule, step by step

1. **When it runs.** Only when the agent finishes with the structured finish tool (`final_answer`) and the answer is a non-empty
   JSON object (a dict). A plain-text answer is never rewritten.
2. **The ledger of known full names.** Every ROS-style full name that appeared in the task text or in a successful tool result
   of this episode. A "full name" is a string that starts with `/` and is followed by letters, digits and underscores separated
   by `/`, for example `/turtle1/cmd_vel`. In free text, a name only counts if the `/` is not preceded by a letter, `/`, `.`, `:` or `-`
   (so `std_srvs/srv/Trigger` is not a name). Names listed in a `nodes` field of a tool result count too.
3. **Which strings are looked at.** Every string *value* in the answer (also inside lists and nested objects) and every *nested key*.
   Top-level keys are never changed. A string is "name-like" only if it matches the whole pattern `letters/digits/underscores`, optionally
   separated by `/` and optionally starting with `/`. A string with a space, an apostrophe, a dot or a colon is not name-like and is never touched.
4. **What it does to a name-like string.**
   - If the string is already a full name of the ledger: leave it.
   - Else find the ledger names that **end with** this string at a `/` boundary (so `cmd_vel` or `turtle1/cmd_vel` matches `/turtle1/cmd_vel`).
     Exactly one match: replace the string by that full name. Two or more matches: leave it and log `reject_ambiguous`.
   - No match and the string is an absolute name (starts with `/`): leave it and log `reject_never_seen`. No match, relative: leave it silently.
5. **Collisions.** If rewriting would make two keys of one object (or two items of one list) identical, none of that group is rewritten (logged `collision`).
   Nothing is overwritten, merged or dropped.
6. Both the original answer and the rewritten one are kept in the trace; the scorer can score either.

In one sentence: *"a short, unambiguous ending of a name the agent has really seen in this episode is completed to the full name."*

## Can it apply to ALFWorld names such as "apple 1"? **No (nothing to match on).**
- "apple 1" contains a space, so it is not name-like (step 3); it would never be examined.
- The ledger would be empty: ALFWorld texts contain no string that starts with `/` (step 2), so there is no full name to complete to.
- ALFWorld is also an exact-match world: a wrong name is not an incomplete name but a different object ("apple 2"). A short form such as "apple"
  has no unique, principled completion without a word list or a mapping, which decision 4 forbids.

## Can it apply to RoboEval room names ("kitchen", "arjun's office")? **No (inert).**
- Names with an apostrophe and space ("arjun's office") are not name-like. A single word such as "kitchen" is name-like, but the ledger is empty
  (no `/`-led names in RoboEval texts or tool results), so it never has a candidate and nothing is rewritten.
- RoboEval's own `go_to` already resolves a short request to a known location (a regular-expression search of each known name inside the
  request). That is part of the benchmark (published semantics), not part of ROSA-Lite.

## Consequence for the comparison
On RoboEval (symbolic) and ALFWorld the XM arm's name rewrite is present in the code but cannot fire; the XM-vs-XE1 difference on these benchmarks therefore
comes from the other three parts (short tool menu, structured finish, errors as text). Per decision 4 this is reported as "nothing to match on",
and no new matching rule was invented to make it fire. (The logged `namefix` handler event of each XM episode shows `changed=false`, which
the aggregate counts confirm: see the results tables.)
