# Stage 1, lab stratum: cross-tier look (tier 1 against tier 2). PLAN, written before any outcome is read (2026-11-26)

Owner approval (2026-11-26): one aggregate result look on the **lab stratum** (run `stage1_lab_20261123`, spec sha256 `f31770471f77...`, same held-out pool, 4 core models, 3 seeds) for the planned secondary comparisons that pair a tier-1 system with a tier-2 system. The protocol already lists them as secondary (RQ1/RQ3; PROTOCOL_DRAFT 5b: "everything else is secondary"). The tier looks compared systems only within one tier, so these were never run. Nothing in this plan has been computed; no outcome of any cross-tier pair has been read.

## Comparisons (first-named system = "primary" of the comparison)
| # | primary (tier) | baseline (tier) | role |
|---|---|---|---|
| 1 | EX-M (tier 1) | S0 (tier 2) | headline for RQ1: method M against original ROSA |
| 2 | EX-M (tier 1) | MT (tier 2) | M against the ported MetaTool mechanism |
| 3 | E1 (tier 1) | S0 (tier 2) | how much a better prompt plus error text alone gives |

All three are **secondary comparisons. No pass/fail verdict is reported**; the frozen analyser prints a verdict string for any comparison, and it is ignored here (it encodes the exam's claim about M against E1, not these questions). Numbers and intervals only.

## Rules (the same rule set as the tier-1 and tier-2 looks; nothing is new except the pairing)
- **Pairing rule.** A pair is the same (pool, task, model, seed): the queue's pair id `pool|task|model|seed`, which does not contain the tier. The primary system's cell is taken from its tier and the baseline system's cell from its tier. The planned denominator comes from the plan (912 pairs per comparison), not from the rows that exist.
- **Quarantine (owner decision 2026-11-23).** Primary analysis = **paired exclusion**: a pair is dropped when either of its two cells is skipped. Sensitivity = **worst case for the first-named system**: a skipped primary-system cell counts as a failure, a skipped baseline-system cell counts as a success, over all planned pairs; tokens are not imputed (no token ratio for the sensitivity). Skipped cells are reported **per system x model x cause**, taken from the durable ledger, for the two systems of the comparison.
- **Descriptive row without pairs containing a capped episode** (iteration cap, backend error, timeout, no answer, validation abort), computed by the frozen analyser, reported as a secondary row.
- **Outcome measures.** Supported-complete difference in percentage points (primary minus baseline) and the total-token ratio (primary over baseline, input plus output tokens), exactly as the frozen analyser defines them.
- **Interval.** Task-clustered percentile bootstrap, 95%, **10,000 draws, seed 20261122** (the frozen analyser's own default).
- **Per-model rows** (4 core models) are secondary and labelled so.
- **Completeness gate.** Run only when every planned cell of both tiers is finished or skipped (no pending cell), the whole-plan full/compact join is clean, outcome fields agree with the launcher's own compaction rule, and no individual quarantine conflicts with a completed row. Otherwise nothing is analysed.
- **Scope.** Lab stratum only; never pooled with the laptop (which has no tier 2). Aggregates only leave the lab: no row, task id or trace.

## Hypotheses and expectations (stated before the look; descriptive, not tested for a verdict)
- Comparison 1: M uses fewer tokens than S0; supported-complete difference not known in advance (tier 1 gave M +3.98 over E1 and tier 2 gave MT -3.07 against S0).
- Comparison 3: E1 differs from S0 by what the better prompt plus error text give; direction not assumed.
- Most pairs contain a capped episode in tier 2 (510 of 879 in the MT/S0 look), so the capped-excluded rows will rest on far fewer pairs; they are descriptive.

## Known threats to the cross-tier comparison (not corrected by this look)
- **Not matched in time or session.** Tier 1 and tier 2 cells were scheduled in different queue blocks, tier 1 on 2026-11-23/24 and tier 2 after the Stage 2 interleaving, from the night of 2026-11-24 into 2026-11-25. Within-tier pairs share a block and a model session; cross-tier pairs do not. Ollama state, GPU contention and model load history can differ. A difference may therefore include a block/time effect that the tier looks do not contain.
- Different systems run through different runners (stock executor for S0, the steady loop for EX-M); this is the intended contrast, not a confound, but it is not a one-factor ablation.
- The pair is the same task, model and seed, but the seed fixes the sampling configuration, not the trajectory; two systems sharing a seed are not correlated episodes in any strong sense. The task clustering in the bootstrap is the only dependence handled.
- Skip patterns differ by tier and cause (Ollama-side "two attempts reached the model"); paired exclusion therefore removes different pairs in the three comparisons, so their denominators differ.

## Tooling (Step 2, fixed here so it is not chosen after seeing results)
`analysis_rev3.py` selects pairs within one tier only (`planned_pairs` filters on a single `tier`), so it cannot be used unchanged. A **dated analysis-only revision** (`research/studies/analysis_rev4_20261126/analysis_rev4.py`) changes only (a) how pairs are selected (an optional `--baseline-tier`, default = `--tier`, which reproduces rev 3 exactly) and (b) removes the key `supported_raw` from a row where it is `None`, which replaces the scratch shim of the tier-2 look. It calls the frozen `analyze_primary.py` (sha256 `8b18afc2e3a57196...`) unchanged and changes no scoring, outcome, quarantine logic or statistic. It is tested on synthetic data and reviewed by Codex before the look is run.

## Execution
On the lab host from a scratch folder as in the earlier looks: `check`, then `analyze ... --result-look-approved`, CPU only, three comparisons. No running queue or GPU job is touched or paused.

## Report
`REPORT.md` and `look.json` in the format of the tier-2 look, with the three comparisons (per-model rows, skipped and excluded counts, rows without capped pairs), a section on what the look does and does not establish, and a disclosure of the code change and its review status. Negative and null results are reported as they come out.
