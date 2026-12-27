"""Synthetic tests of analysis_rev5 (no held-out data, no ROS, no model). Run from the repository root:
  PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 uv run --with pytest python -m pytest research/studies/analysis_rev5_20261124/tests -q -p no:cacheprovider"""
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "final_exam_draft_20261118" / "exam_queue"))
import analysis_rev5 as R  # noqa: E402
import queue_core as Q  # noqa: E402

SALT = "test-salt"
MODELS = ["m1", "m2"]
SPEC = {"name": "synthetic", "master_seed": 7, "temperature": 0.7, "models": MODELS,
        "pools": {"p": {"tasks": {f"t{i}": "env" for i in range(1, 5)}}},
        "tiers": [{"name": "tier1", "systems": ["EX-M", "E1"], "pools": ["p"], "seeds": [1, 2]}, {"name": "tier2", "systems": ["S0", "MT"], "pools": ["p"], "seeds": [1]}]}
OPAQUE = R.opaque_factory(SALT)
A = R.load_analyzer()


def plan_of(tmp_path):
    path = tmp_path / "spec.json"
    path.write_text(json.dumps(SPEC))
    return Q.my_cells(Q.build_cells(Q.load_spec(path)), "laptop", Q.parse_machines("laptop:1")), path


def compact_row(cell, supported, tokens=100):
    return dict(cell=OPAQUE(cell["id"]), pair=OPAQUE(cell["pair"]), task=OPAQUE(cell["pool"] + cell["task"]), pool=cell["pool"], tier=cell["tier"], system=cell["system"], model=cell["model"],
                seed=cell["seed"], machine="laptop", supported=supported, ending="supported" if supported else "unsupported", requests=3, input_tokens=tokens, output_tokens=tokens, wall_seconds=1.0)


def full_row(cell, supported, tokens):
    return dict(cell_id=cell["id"], supported_complete=supported, llm_requests=3, input_tokens=tokens, output_tokens=tokens, aborts=[], answer={"a": 1})


def snapshot(tmp_path, skipped=(), groups=(), pending=(), m_wins=lambda cell: True, e1_wins=lambda cell: False, ledger=(), prestart=None, only_tiers=("tier1", "tier2")):
    plan, _ = plan_of(tmp_path)
    full, compact, full_rows = [], [], []
    for cell in plan:
        if cell["id"] in skipped or cell["id"] in pending or cell["tier"] not in only_tiers:
            continue
        if f"{cell['model']}|{cell['env']}|{cell['tier']}" in groups:
            continue
        wins = m_wins(cell) if cell["system"] == "EX-M" else e1_wins(cell) if cell["system"] == "E1" else True
        full.append(cell["id"])
        tokens = 50 if cell["system"] == "EX-M" else 100
        full_rows.append(full_row(cell, wins, tokens))
        compact.append(compact_row(cell, wins, tokens=tokens))
    return dict(plan=plan, machine="laptop", salt=SALT, spec_sha256="x", full_ids=full, full_rows=full_rows, adjudicated=set(), compact=compact, ledger=list(ledger), quarantined_cells=set(skipped), quarantined_groups=set(groups),
                accepted_duplicates=set(), prestart_ids=prestart, input_sha256={})


def pair_cells(plan, tier="tier1"):
    pairs = {}
    for c in plan:
        if c["tier"] == tier:
            pairs.setdefault(c["pair"], {})[c["system"]] = c
    return pairs


def run(snap, expected=0, draws=200):
    report = R.assess(snap, "tier1", "EX-M", "E1", MODELS, expected)
    results = R.compute(snap, report, A, "EX-M", "E1", MODELS, draws, 1, Q) if report["status"] == "analysable" else None
    return report, results


def test_clean_tier_has_plan_derived_denominator_and_sensitivity_equals_primary(tmp_path):
    report, results = run(snapshot(tmp_path))
    assert report["status"] == "analysable" and report["planned_pairs"] == 16 and report["pairs_excluded"] == 0
    primary, sensitivity = results["all"]["primary"]["primary_comparison"], results["all"]["sensitivity"]
    assert primary["pairs"] == 16 and results["all"]["primary"]["status"] == "FINAL"
    assert primary["difference_points"] == pytest.approx(100.0) == pytest.approx(sensitivity["difference_points"])
    assert primary["token_ratio"] == pytest.approx(0.5)


def test_skipped_m_cell_pair_is_excluded_and_sensitivity_is_worst_case(tmp_path):
    plan, _ = plan_of(tmp_path)
    pairs = pair_cells(plan)
    pair = next(iter(pairs.values()))
    snap = snapshot(tmp_path, skipped={pair["EX-M"]["id"]}, m_wins=lambda c: True, e1_wins=lambda c: False)
    report, results = run(snap)
    assert report["pairs_excluded"] == 1 and report["primary_denominator"] == 15
    assert results["all"]["primary"]["status"] == "FINAL" and results["all"]["primary"]["primary_comparison"]["pairs"] == 15
    s = results["all"]["sensitivity"]
    assert s["pairs"] == 16 and s["supported_primary"] == 15 and s["supported_baseline"] == 0        # the skipped M cell counts as failure


def test_skipped_baseline_cell_counts_as_success_in_sensitivity(tmp_path):
    plan, _ = plan_of(tmp_path)
    pair = next(iter(pair_cells(plan).values()))
    report, results = run(snapshot(tmp_path, skipped={pair["E1"]["id"]}))
    s = results["all"]["sensitivity"]
    assert report["pairs_excluded"] == 1 and s["supported_primary"] == 16 and s["supported_baseline"] == 1   # the observed M success is kept


def test_both_cells_skipped_counts_one_pair_and_m_fails_e1_succeeds(tmp_path):
    plan, _ = plan_of(tmp_path)
    pair = next(iter(pair_cells(plan).values()))
    report, results = run(snapshot(tmp_path, skipped={pair["EX-M"]["id"], pair["E1"]["id"]}))
    s = results["all"]["sensitivity"]
    assert report["pairs_excluded"] == 1 and report["primary_denominator"] == 15
    assert s["supported_primary"] == 15 and s["supported_baseline"] == 1


def test_block_group_quarantine_is_skipped_and_reported_with_its_cause(tmp_path):
    report, results = run(snapshot(tmp_path, groups={"m2|env|tier1"}))
    assert report["status"] == "analysable" and report["pairs_excluded"] == 8 and report["primary_denominator"] == 8
    assert {r["cause"] for r in report["skipped_by_system_model_cause"]} == {"block_group_quarantine"}
    assert {(r["system"], r["model"], r["cells"]) for r in report["skipped_by_system_model_cause"]} == {("EX-M", "m2", 8), ("E1", "m2", 8)}


def test_skipped_cells_reported_per_system_model_cause(tmp_path):
    plan, _ = plan_of(tmp_path)
    cells = [next(iter(v.values())) for v in list(pair_cells(plan).values())[:2]]
    ids = [c["id"] for c in cells]
    ledger = [dict(event="interrupted", cell_id=ids[0], requests_seen=2), dict(event="failed_after_requests", cell_id=ids[0], requests_seen=1), dict(event="quarantined", cell_id=ids[0], reason="x"),
              dict(event="quarantined", cell_id=ids[1], reason="failure count reached the quarantine limit")]
    report, _ = run(snapshot(tmp_path, skipped=set(ids), ledger=ledger))
    causes = {r["cause"] for r in report["skipped_by_system_model_cause"]}
    assert causes == {"two_attempts_reached_model(failed_after_requests+interrupted)", "failure_count_limit"}
    assert sum(r["cells"] for r in report["skipped_by_system_model_cause"]) == 2


def test_cross_tier_orphan_blocks_every_tier(tmp_path):
    snap = snapshot(tmp_path)
    orphan = next(c for c in snap["plan"] if c["tier"] == "tier2")
    snap["full_ids"].remove(orphan["id"])                          # a PLANNED tier-2 cell whose full row is missing, compact row present
    report = R.assess(snap, "tier1", "EX-M", "E1", MODELS, 0)
    assert report["status"] == "integrity_problem" and any("without a full row" in p for p in report["problems"])


def test_full_row_without_compact_and_field_mismatch_and_repeats(tmp_path):
    snap = snapshot(tmp_path)
    snap["compact"].pop()
    assert any("without a compact row" in p for p in R.validate(snap))
    snap = snapshot(tmp_path)
    snap["compact"][0] = dict(snap["compact"][0], pair="deadbeef0000")
    assert any("disagree with the plan" in p for p in R.validate(snap))
    snap = snapshot(tmp_path)
    snap["compact"].append(snap["compact"][3])
    assert any("repeated" in p for p in R.validate(snap))
    snap = snapshot(tmp_path)
    snap["full_ids"].append("p|ghost|EX-M|m1|1")
    assert any("outside the plan" in p for p in R.validate(snap))


def test_pending_cell_blocks_the_look_and_a_missing_pair_does_not_shrink_the_denominator(tmp_path):
    plan, _ = plan_of(tmp_path)
    pair = next(iter(pair_cells(plan).values()))
    report = R.assess(snapshot(tmp_path, pending={pair["EX-M"]["id"], pair["E1"]["id"]}), "tier1", "EX-M", "E1", MODELS, 0)
    assert report["status"] == "not_analysable_pending_cells" and report["planned_pairs"] == 16


def test_prestart_cohort_is_never_skipped_silently(tmp_path):
    plan, _ = plan_of(tmp_path)
    pair = next(iter(pair_cells(plan).values()))
    ids = [pair["EX-M"]["id"], pair["E1"]["id"]]
    with pytest.raises(R.IntegrityError, match="missing"):
        R.assess(snapshot(tmp_path), "tier1", "EX-M", "E1", MODELS, 2)
    with pytest.raises(R.IntegrityError, match="expected 2"):
        R.assess(snapshot(tmp_path, prestart=ids[:1]), "tier1", "EX-M", "E1", MODELS, 2)
    with pytest.raises(R.IntegrityError, match="not planned, finished"):
        R.assess(snapshot(tmp_path, prestart=["p|ghost|EX-M|m1|1", ids[1]]), "tier1", "EX-M", "E1", MODELS, 2)
    with pytest.raises(R.IntegrityError, match="is 0"):
        R.assess(snapshot(tmp_path, prestart=ids), "tier1", "EX-M", "E1", MODELS, 0)
    report, results = run(snapshot(tmp_path, prestart=ids), expected=2)
    assert set(results) == {"all", "without_prestart"} and report["prestart_pairs"] == 1
    assert results["all"]["primary"]["primary_comparison"]["pairs"] == 16 and results["without_prestart"]["primary"]["primary_comparison"]["pairs"] == 15
    assert results["without_prestart"]["primary_denominator"] == 15


def test_prestart_pair_that_is_also_skipped_is_not_double_counted(tmp_path):
    plan, _ = plan_of(tmp_path)
    pair = next(iter(pair_cells(plan).values()))
    ids = [pair["EX-M"]["id"], pair["E1"]["id"]]
    snap = snapshot(tmp_path, prestart=ids)
    other = list(pair_cells(plan).values())[1]
    snap2 = snapshot(tmp_path, prestart=ids, skipped={other["E1"]["id"]})
    _, results = run(snap2, expected=2)
    assert results["all"]["primary_denominator"] == 15 and results["without_prestart"]["primary_denominator"] == 14 and snap is not None


def test_machines_are_never_pooled_and_files_are_read_once(tmp_path):
    with pytest.raises(R.IntegrityError, match="never pooled"):
        R.load_snapshot(Q, tmp_path / "spec.json", "run", "all", "all:1")
    plan, spec_path = plan_of(tmp_path)
    artifacts, compact = tmp_path / "art", tmp_path / "cmp"
    (artifacts / "run").mkdir(parents=True)
    (compact / "run").mkdir(parents=True)
    snap = snapshot(tmp_path)
    (artifacts / "run" / "RESULTS_LOG_laptop.jsonl").write_text("".join(json.dumps(r) + "\n" for r in snap["full_rows"]))
    (compact / "run" / "compact_laptop.jsonl").write_text("".join(json.dumps(r) + "\n" for r in snap["compact"]))
    loaded = R.load_snapshot(Q, spec_path, "run", "laptop", "laptop:1", artifacts, compact, SALT)
    assert R.validate(loaded) == [] and set(loaded["input_sha256"]) == {"full", "compact"} and loaded["quarantined_cells"] == set()
    (compact / "run" / "compact_laptop.jsonl").write_text('{"cell": "a"}\n{torn')
    with pytest.raises(R.IntegrityError, match="not valid JSON"):
        R.load_snapshot(Q, spec_path, "run", "laptop", "laptop:1", artifacts, compact, SALT)


def test_check_output_has_no_outcome_fields_and_analyze_needs_the_approval_flag(tmp_path, capsys):
    plan, spec_path = plan_of(tmp_path)
    artifacts, compact = tmp_path / "art", tmp_path / "cmp"
    (artifacts / "run").mkdir(parents=True)
    (compact / "run").mkdir(parents=True)
    snap, rule = bridge_snapshot(tmp_path)
    (artifacts / "run" / "RESULTS_LOG_laptop.jsonl").write_text("".join(json.dumps(r) + "\n" for r in snap["full_rows"]))
    (compact / "run" / "compact_laptop.jsonl").write_text("".join(json.dumps(r) + "\n" for r in snap["compact"]))
    expected = {f["cell_id"]: rule(f, SALT) for f in snap["full_rows"]}                              # stand-in launcher file: returns the faithful compact row of each cell
    (tmp_path / "expected.json").write_text(json.dumps(expected))
    launcher = tmp_path / "launcher.py"
    launcher.write_text(f"import json\nEXPECTED = json.load(open({str(tmp_path / 'expected.json')!r}))\ndef compact_result(row, salt, base_compact):\n    return dict(EXPECTED[row['cell_id']])\n")
    common = ["--spec", str(spec_path), "--run-name", "run", "--machine", "laptop", "--machines", "laptop:1", "--tier", "tier1", "--primary", "EX-M", "--baseline", "E1", "--prestart-expected", "0",
              "--artifacts", str(artifacts), "--compact", str(compact), "--salt", SALT, "--models", *MODELS]
    assert R.main(["check", *common]) == 0
    text = capsys.readouterr().out
    assert "supported" not in text and "difference" not in text and "token" not in text
    assert R.main(["analyze", *common, "--out", str(tmp_path / "out"), "--compaction-from", str(launcher)]) == 2
    assert not (tmp_path / "out.json").exists()
    assert R.main(["analyze", *common, "--out", str(tmp_path / "out"), "--result-look-approved", "--draws", "100"]) == 2          # no launcher rule: refused
    assert not (tmp_path / "out.json").exists()
    assert R.main(["analyze", *common, "--out", str(tmp_path / "out"), "--result-look-approved", "--draws", "100", "--compaction-from", str(launcher)]) == 0
    saved = json.loads((tmp_path / "out.json").read_text())
    assert saved["results"]["all"]["primary_denominator"] == 16 and saved["report"]["input_sha256"].keys() == {"full", "compact"}
    assert saved["compaction_from"] == R.launcher_metadata(str(launcher))


def test_codex_1a_compact_task_identity_mismatch_blocks(tmp_path):
    snap = snapshot(tmp_path)
    snap["compact"][2] = dict(snap["compact"][2], task="0123456789ab")
    report = R.assess(snap, "tier1", "EX-M", "E1", MODELS, 0)
    assert report["status"] == "integrity_problem" and any("disagree with the plan" in p for p in report["problems"])


def test_codex_1b_compact_machine_mismatch_blocks(tmp_path):
    snap = snapshot(tmp_path)
    snap["compact"][2] = dict(snap["compact"][2], machine="lab")
    report = R.assess(snap, "tier1", "EX-M", "E1", MODELS, 0)
    assert report["status"] == "integrity_problem" and any("disagree with the plan" in p for p in report["problems"])


def test_codex_2_flipped_compact_supported_flag_blocks_the_comparison_but_check_stays_outcome_blind(tmp_path):
    snap = snapshot(tmp_path)
    index = next(i for i, r in enumerate(snap["compact"]) if r["system"] == "EX-M")
    snap["compact"][index] = dict(snap["compact"][index], supported=False, ending="unsupported")      # the full row still says supported
    report = R.assess(snap, "tier1", "EX-M", "E1", MODELS, 0)
    assert report["status"] == "analysable"                                                            # `check` does not compare outcomes
    with pytest.raises(R.IntegrityError, match="disagree with their accepted full row"):
        R.compute(snap, report, A, "EX-M", "E1", MODELS, 100, 1, Q)
    snap["compact"][index] = dict(snap["compact"][index], supported=True, ending="supported", input_tokens=999)   # a token field, same check
    with pytest.raises(R.IntegrityError, match="disagree"):
        R.compute(snap, R.assess(snap, "tier1", "EX-M", "E1", MODELS, 0), A, "EX-M", "E1", MODELS, 100, 1, Q)


def test_codex_3_individual_quarantine_of_a_completed_cell_blocks_until_adjudicated(tmp_path):
    snap = snapshot(tmp_path)
    victim = next(c for c in snap["plan"] if c["tier"] == "tier1" and c["system"] == "EX-M")["id"]
    snap["quarantined_cells"] = {victim}
    report = R.assess(snap, "tier1", "EX-M", "E1", MODELS, 0)
    assert report["status"] == "integrity_problem" and any("adjudicate" in p for p in report["problems"])
    snap["adjudicated"] = {victim}                                  # the owner decided the finished row stands
    report = R.assess(snap, "tier1", "EX-M", "E1", MODELS, 0)
    assert report["status"] == "analysable" and report["pairs_excluded"] == 0 and report["listed_in_quarantine_but_finished"] == [victim]


def test_finished_cells_inside_a_later_quarantined_group_are_not_a_conflict(tmp_path):
    snap = snapshot(tmp_path)
    snap["quarantined_groups"] = {"m1|env|tier1"}                   # cells already finished stay valid observations
    report = R.assess(snap, "tier1", "EX-M", "E1", MODELS, 0)
    assert report["status"] == "analysable" and report["pairs_excluded"] == 0


def test_denominator_guard_blocks_when_the_analyzer_pairs_fewer_than_the_plan(tmp_path):
    snap = snapshot(tmp_path)
    report = R.assess(snap, "tier1", "EX-M", "E1", MODELS, 0)
    class ShortAnalyzer:
        MARGIN_POINTS = A.MARGIN_POINTS
        bootstrap = staticmethod(A.bootstrap)
        @staticmethod
        def analyse(rows, *args):
            return A.analyse(rows[2:], *args)
    with pytest.raises(R.IntegrityError, match="plan gives"):
        R.compute(snap, report, ShortAnalyzer, "EX-M", "E1", MODELS, 100, 1, Q)


def bridge_snapshot(tmp_path):
    """A Stage 1 custody-like snapshot: full rows with ending "answer", no aborts/answer keys, plus exact/supported_raw/name_fix_changed; compact rows carry the 21-key schema. Returns snapshot and a
    stand-in for the launcher's compact_result that rebuilds the whole compact row from the full row (as the real one does through queue_core.compact)."""
    snap = snapshot(tmp_path)
    by_id = {c["id"]: c for c in snap["plan"]}
    for f in snap["full_rows"]:
        f.pop("aborts"); f.pop("answer"); f["ending"] = "answer"
        f["exact"], f["supported_raw"], f["name_fix_changed"] = True, f["supported_complete"], False
    for c in snap["compact"]:
        c.update(native_ops=0, gpu_state="not_recorded", gpu_samples=None, exact=True, supported_raw=c["supported"], name_fix_changed=False)

    def rule(full, salt):
        cell = by_id[full["cell_id"]]
        row = compact_row(cell, bool(full["supported_complete"]), tokens=full["input_tokens"])
        return dict(row, native_ops=0, gpu_state="not_recorded", gpu_samples=None, exact=full["exact"], supported_raw=full["supported_raw"], name_fix_changed=full["name_fix_changed"])
    return snap, rule


def test_launcher_compaction_rule_is_used_when_given(tmp_path):
    """The Stage 1 custody bridge case: the default derivation cannot read these rows (2026-11-24 finding); the launcher's own rule passes them and still catches a real disagreement."""
    snap, rule = bridge_snapshot(tmp_path)
    report = R.assess(snap, "tier1", "EX-M", "E1", MODELS, 0)
    with pytest.raises(R.IntegrityError, match="pass --compaction-from"):                            # the default derivation cannot verify these rows (2026-11-24 finding; now refused up front)
        R.compute(snap, report, A, "EX-M", "E1", MODELS, 100, 1, Q)
    R.compute(snap, report, A, "EX-M", "E1", MODELS, 100, 1, Q, rule)                               # passes
    index = next(i for i, r in enumerate(snap["compact"]) if r["system"] == "EX-M")
    snap["compact"][index] = dict(snap["compact"][index], ending="unsupported", supported=False)    # a genuine disagreement is still blocked
    with pytest.raises(R.IntegrityError, match="disagree"):
        R.compute(snap, report, A, "EX-M", "E1", MODELS, 100, 1, Q, rule)


def test_launcher_compaction_also_checks_the_name_fix_fields(tmp_path):
    snap, rule = bridge_snapshot(tmp_path)
    for c in snap["compact"]:
        c.pop("supported_raw")                                                                      # missing key: reported as disagreement
    with pytest.raises(R.IntegrityError, match="supported_raw"):
        R.validate_outcome_fields(snap, Q, rule)


def test_legacy_full_rows_without_model_and_seed_get_them_from_the_cell_id(tmp_path):
    snap, rule = bridge_snapshot(tmp_path)
    legacy = snap["full_rows"][0]
    expected_model = legacy["cell_id"].split("|")[3]
    assert "model" not in legacy and R.with_identity(legacy)["model"] == expected_model and R.with_identity(legacy)["seed"] == int(legacy["cell_id"].split("|")[4])
    seen = []
    def spy(full, salt):
        seen.append((full["model"], full["seed"]))                                                 # the rule needs both, as queue_core.compact does
        return rule(full, salt)
    R.validate_outcome_fields(snap, Q, spy)
    assert len(seen) == len(snap["full_rows"])


# ---------------------------------------------------------------------------------------------- rev 5: the Codex re-review of 60a8ffe
def test_extra_analyzer_read_key_in_a_compact_row_blocks_the_comparison(tmp_path):
    """BLOCKER of the re-review: `supported_complete` (the analyzer prefers it to `supported`) added to a compact row passed the old check and changed the primary result."""
    snap, rule = bridge_snapshot(tmp_path)
    index = next(i for i, r in enumerate(snap["compact"]) if r["system"] == "EX-M")
    snap["compact"][index]["supported_complete"] = not snap["compact"][index]["supported"]
    report = R.assess(snap, "tier1", "EX-M", "E1", MODELS, 0)
    with pytest.raises(R.IntegrityError, match="supported_complete"):
        R.compute(snap, report, A, "EX-M", "E1", MODELS, 100, 1, Q, rule)
    with pytest.raises(R.IntegrityError, match="outside the known compact schema"):                 # also without a launcher rule (default derivation)
        R.validate_outcome_fields(snap, Q)


def test_llm_requests_key_is_also_unexpected(tmp_path):
    snap, rule = bridge_snapshot(tmp_path)
    snap["compact"][0]["llm_requests"] = 0
    with pytest.raises(R.IntegrityError, match="llm_requests"):
        R.validate_outcome_fields(snap, Q, rule)


def test_extra_key_in_a_tier_that_is_not_compared_still_blocks(tmp_path):
    snap, rule = bridge_snapshot(tmp_path)
    index = next(i for i, r in enumerate(snap["compact"]) if r["tier"] == "tier2")
    snap["compact"][index]["rogue"] = 1
    with pytest.raises(R.IntegrityError, match="rogue"):
        R.validate_outcome_fields(snap, Q, rule)


def test_missing_key_is_not_equal_to_a_null_value(tmp_path):
    snap, rule = bridge_snapshot(tmp_path)
    for f in snap["full_rows"]:
        f["supported_raw"] = None
    for c in snap["compact"]:
        c["supported_raw"] = None
    R.validate_outcome_fields(snap, Q, lambda full, salt: dict(rule(dict(full, supported_raw=None), salt), supported_raw=None))      # null equals null
    for c in snap["compact"]:
        c.pop("supported_raw")
    with pytest.raises(R.IntegrityError, match="supported_raw"):                                    # missing key against an expected null: now a disagreement
        R.validate_outcome_fields(snap, Q, lambda full, salt: dict(rule(dict(full, supported_raw=None), salt), supported_raw=None))


def test_non_outcome_key_value_difference_is_caught_with_a_launcher_rule(tmp_path):
    snap, rule = bridge_snapshot(tmp_path)
    snap["compact"][3]["wall_seconds"] = 999.0
    with pytest.raises(R.IntegrityError, match="wall_seconds"):
        R.validate_outcome_fields(snap, Q, rule)


def test_vacuous_or_incomplete_compaction_rule_is_refused(tmp_path):
    snap, rule = bridge_snapshot(tmp_path)
    with pytest.raises(R.IntegrityError, match="vacuous"):
        R.validate_outcome_fields(snap, Q, lambda full, salt: {})
    with pytest.raises(R.IntegrityError, match="vacuous"):
        R.validate_outcome_fields(snap, Q, lambda full, salt: {k: v for k, v in rule(full, salt).items() if k != "exact"})


def test_extra_key_in_the_launcher_rule_output_that_the_stored_row_lacks_is_a_disagreement(tmp_path):
    snap, rule = bridge_snapshot(tmp_path)
    with pytest.raises(R.IntegrityError, match="disagree"):
        R.validate_outcome_fields(snap, Q, lambda full, salt: dict(rule(full, salt), native_ops=5))


def test_allowlisted_duplicate_full_rows_that_disagree_on_any_compact_key_block(tmp_path):
    snap, rule = bridge_snapshot(tmp_path)
    twin = dict(snap["full_rows"][0], exact=False)
    snap["full_rows"].append(twin)
    with pytest.raises(R.IntegrityError, match="duplicate_full_rows"):
        R.validate_outcome_fields(snap, Q, rule)


def test_default_path_refuses_compact_rows_with_custody_bridge_fields(tmp_path):
    """Second re-review blocker: without a launcher rule, supported_raw/name_fix_changed were never compared, and changing them changed the analyzer's flip counts."""
    snap, rule = bridge_snapshot(tmp_path)
    with pytest.raises(R.IntegrityError, match="pass --compaction-from"):
        R.validate_outcome_fields(snap, Q)
    R.validate_outcome_fields(snap, Q, rule)                                                       # with the launcher rule the same rows pass


def test_telemetry_values_are_not_compared_but_their_keys_must_exist(tmp_path):
    snap, rule = bridge_snapshot(tmp_path)
    snap["compact"][2]["gpu_state"], snap["compact"][2]["gpu_samples"] = "contended", 7
    R.validate_outcome_fields(snap, Q, rule)                                                       # queue reconcile ignores them as well; the analyzer never reads them
    snap["compact"][2].pop("gpu_samples")
    with pytest.raises(R.IntegrityError, match="gpu_samples"):
        R.validate_outcome_fields(snap, Q, rule)


def test_launcher_metadata_records_path_and_sha256(tmp_path):
    f = tmp_path / "bridge.py"
    f.write_text("x = 1\n")
    meta = R.launcher_metadata(str(f))
    assert meta == dict(path=str(f.resolve()), sha256=__import__("hashlib").sha256(b"x = 1\n").hexdigest())


def test_accepted_duplicates_may_differ_in_telemetry_and_timing_but_not_in_analyzer_read_fields(tmp_path):
    snap, rule = bridge_snapshot(tmp_path)
    original = snap["full_rows"][0]
    snap["full_rows"].append(dict(original, wall_seconds=5.0, gpu_state={"state": "contended", "samples": 9}))                # rule below makes these differ
    differing = lambda full, salt: dict(rule(full, salt), wall_seconds=full.get("wall_seconds", 1.0), gpu_state=(full.get("gpu_state") or {}).get("state", "not_recorded"),
                                        gpu_samples=(full.get("gpu_state") or {}).get("samples"))
    for c in snap["compact"]:
        if c["cell"] == OPAQUE(original["cell_id"]):
            c.update(wall_seconds=original.get("wall_seconds", 1.0), gpu_state="not_recorded", gpu_samples=None)
    R.validate_outcome_fields(snap, Q, differing)                                                  # timing/telemetry differences between duplicates are accepted
    snap["full_rows"].append(dict(original, supported_raw=not original["supported_raw"]))
    with pytest.raises(R.IntegrityError, match="duplicate_full_rows"):
        R.validate_outcome_fields(snap, Q, rule)


def test_analyze_refuses_to_run_without_the_launcher_rule(capsys):
    code = R.main(["analyze", "--spec", "s", "--run-name", "r", "--machine", "lab", "--machines", "lab:1", "--tier", "t", "--primary", "A", "--baseline", "B", "--prestart-expected", "0",
                   "--out", "/nonexistent/x", "--result-look-approved"])
    assert code == 2 and "--compaction-from" in capsys.readouterr().err


# ---------------------------------------------------------------------------------------------- rev 4: cross-tier pairing and the supported_raw None fix
def cross(snap, primary, baseline, expected=0, draws=200, primary_tier="tier1", baseline_tier="tier2"):
    report = R.assess(snap, primary_tier, primary, baseline, MODELS, expected, baseline_tier)
    results = R.compute(snap, report, A, primary, baseline, MODELS, draws, 1, Q) if report["status"] == "analysable" else None
    return report, results


def set_outcome(snap, system, supported_of, tokens):
    """Overwrite the full and compact rows of every cell of `system` (hand-set outcomes for the cross-tier tests)."""
    planned = {c["id"]: c for c in snap["plan"]}
    for f in snap["full_rows"]:
        if planned[f["cell_id"]]["system"] == system:
            f["supported_complete"], f["input_tokens"], f["output_tokens"] = supported_of(planned[f["cell_id"]]), tokens, tokens
    for c in snap["compact"]:
        if c["system"] == system:
            cell = next(p for p in planned.values() if OPAQUE(p["id"]) == c["cell"])
            c.update(supported=supported_of(cell), ending="supported" if supported_of(cell) else "unsupported", input_tokens=tokens, output_tokens=tokens)


def test_same_tier_call_is_unchanged_by_the_baseline_tier_argument(tmp_path):
    snap = snapshot(tmp_path)
    assert R.assess(snap, "tier1", "EX-M", "E1", MODELS, 0)["primary_denominator"] == R.assess(snap, "tier1", "EX-M", "E1", MODELS, 0, "tier1")["primary_denominator"] == 16


def test_cross_tier_pairs_come_from_the_plan_with_one_cell_per_tier(tmp_path):
    """tier 1 has seeds 1 and 2, tier 2 has seed 1 only, so only the seed-1 pair ids exist in both tiers: 4 tasks x 2 models = 8 planned pairs."""
    snap = snapshot(tmp_path)
    pairs = R.planned_pairs(snap, "tier1", "EX-M", "S0", MODELS, "tier2")
    assert len(pairs) == 8 and all(v["EX-M"]["tier"] == "tier1" and v["S0"]["tier"] == "tier2" and v["EX-M"]["seed"] == 1 == v["S0"]["seed"] for v in pairs.values())
    assert all(v["EX-M"]["pair"] == v["S0"]["pair"] for v in pairs.values())
    assert len(R.planned_pairs(snap, "tier1", "E1", "S0", MODELS, "tier2")) == 8 and len(R.planned_pairs(snap, "tier1", "EX-M", "S0", MODELS, "tier1")) == 0     # S0 is not in tier 1


def test_cross_tier_result_matches_a_hand_count(tmp_path):
    snap = snapshot(tmp_path)                                                       # EX-M: always supported, 50+50 tokens; tier-2 S0 below
    set_outcome(snap, "S0", lambda c: c["task"] in ("t1", "t2"), 200)               # S0 supported on 2 of 4 tasks, 400 tokens per cell
    report, results = cross(snap, "EX-M", "S0")
    p = results["all"]["primary"]["primary_comparison"]
    assert report["planned_pairs"] == 8 and report["primary_denominator"] == 8 and results["all"]["primary"]["status"] == "FINAL" and results["all"]["primary"]["unpaired_cells"] == 0
    assert p["pairs"] == 8 and p["supported_primary"] == 8 and p["supported_baseline"] == 4
    assert p["difference_points"] == pytest.approx(50.0) and p["token_ratio"] == pytest.approx(100 / 400)
    assert results["all"]["sensitivity"]["difference_points"] == pytest.approx(50.0)


def test_cross_tier_paired_exclusion_and_worst_case_direction_for_the_first_named_system(tmp_path):
    plan, _ = plan_of(tmp_path)
    by_pair = {}
    for c in plan:
        by_pair.setdefault(c["pair"], {})[(c["tier"], c["system"])] = c
    seed1 = [v for v in by_pair.values() if ("tier2", "S0") in v and ("tier1", "EX-M") in v]
    skipped_s0 = seed1[0][("tier2", "S0")]["id"]
    skipped_m = seed1[1][("tier1", "EX-M")]["id"]
    snap = snapshot(tmp_path, skipped={skipped_s0, skipped_m})
    set_outcome(snap, "S0", lambda c: False, 100)
    report, results = cross(snap, "EX-M", "S0")
    assert report["pairs_excluded"] == 2 and report["primary_denominator"] == 6 and results["all"]["primary"]["primary_comparison"]["pairs"] == 6
    s = results["all"]["sensitivity"]
    assert s["pairs"] == 8 and s["supported_primary"] == 7 and s["supported_baseline"] == 1      # skipped EX-M cell = failure; skipped S0 cell = success; the observed counterparts are kept
    causes = {(r["tier"], r["system"], r["model"]) for r in report["skipped_by_system_model_cause"]}
    assert any(t == "tier2" and s_ == "S0" for t, s_, _ in causes) and any(t == "tier1" and s_ == "EX-M" for t, s_, _ in causes)


def test_cross_tier_baseline_first_naming_reverses_the_worst_case(tmp_path):
    """Comparison 3 names E1 first: a skipped E1 cell is the failure, a skipped S0 cell is the success."""
    plan, _ = plan_of(tmp_path)
    pair = next(v for v in [{(c["tier"], c["system"]): c for c in plan if c["pair"] == p} for p in {c["pair"] for c in plan}] if ("tier2", "S0") in v)
    snap = snapshot(tmp_path, skipped={pair[("tier1", "E1")]["id"]}, e1_wins=lambda c: True)
    set_outcome(snap, "S0", lambda c: False, 100)
    report, results = cross(snap, "E1", "S0")
    s = results["all"]["sensitivity"]
    assert report["pairs_excluded"] == 1 and s["supported_primary"] == 7 and s["supported_baseline"] == 0


def test_cross_tier_look_is_blocked_by_a_pending_cell_in_either_tier_but_a_one_tier_look_is_not(tmp_path):
    plan, _ = plan_of(tmp_path)
    s0_cell = next(c for c in plan if c["tier"] == "tier2" and c["system"] == "S0")
    snap = snapshot(tmp_path, pending={s0_cell["id"]})
    assert R.assess(snap, "tier1", "EX-M", "S0", MODELS, 0, "tier2")["status"] == "not_analysable_pending_cells"
    assert R.assess(snap, "tier1", "EX-M", "E1", MODELS, 0)["status"] == "analysable"
    assert R.assess(snap, "tier1", "EX-M", "S0", MODELS, 0, "tier2")["planned_pairs"] == 8                # the denominator does not shrink


def test_cross_tier_requires_a_tier_with_cells_and_two_different_systems(tmp_path):
    snap = snapshot(tmp_path)
    with pytest.raises(R.IntegrityError, match="no cells"):
        R.assess(snap, "tier1", "EX-M", "S0", MODELS, 0, "tier9")
    with pytest.raises(R.IntegrityError, match="same system"):
        R.assess(snap, "tier1", "E1", "E1", MODELS, 0, "tier1")


def test_supported_raw_none_no_longer_crashes_the_frozen_analyser(tmp_path):
    """The tier-2 case: MT-like rows carry supported_raw=None. Without rev 4's fix the frozen analyser raised TypeError. Primary MT-like system = S0 here (any system whose rows carry None)."""
    snap = snapshot(tmp_path)
    for c in snap["compact"]:
        if c["system"] == "S0":
            c["supported_raw"] = None
    for f in snap["full_rows"]:
        if f["cell_id"].split("|")[2] == "S0" or "|S0|" in f["cell_id"]:
            f["supported_raw"] = None
    report = R.assess(snap, "tier2", "S0", "MT", MODELS, 0)
    results = R.compute(snap, report, A, "S0", "MT", MODELS, 100, 1)                                # no Q: outcome-field check skipped, as in the other direct-compute tests
    assert results["all"]["primary"]["name_fix_both_ways"].startswith("not available")


def test_supported_raw_present_is_kept_so_name_fix_both_ways_still_works(tmp_path):
    snap = snapshot(tmp_path)
    for c in snap["compact"]:
        if c["system"] == "EX-M":
            c["supported_raw"], c["name_fix_changed"] = c["supported"], False
    report = R.assess(snap, "tier1", "EX-M", "E1", MODELS, 0)
    results = R.compute(snap, report, A, "EX-M", "E1", MODELS, 100, 1)
    assert isinstance(results["all"]["primary"]["name_fix_both_ways"], dict) and results["all"]["primary"]["name_fix_both_ways"]["rewritten_answers"] == 0
