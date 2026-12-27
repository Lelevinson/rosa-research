"""Hash manifest of the Stage 2 code (CANDIDATE until the owner approves the Stage 2 protocol; this script does not freeze anything by itself).
  python3 freeze_stage2.py write    writes FREEZE_STAGE2_CANDIDATE.json (sha256 of every listed file + the git head)
  python3 freeze_stage2.py freeze --spec S --live-check-record R --timing-record T --approved-by NAME   the freeze step (see `freeze`)
  python3 freeze_stage2.py revise --reason TEXT --owner-instruction TEXT [--dry-run]   record changed analysis-only files in a dated FREEZE_STAGE2_REV<n>.json (see REVISION_SCOPE)
  python3 freeze_stage2.py audit   how every pinned file stands (unchanged / revised / DIFFERS) and a cross-check against git since the freeze
  python3 freeze_stage2.py verify-frozen [--check-ollama]   exit 0 only if FREEZE_STAGE2.json verifies (and, with the flag, the running Ollama version and core-model digests equal the frozen ones)
  python3 freeze_stage2.py verify   exit 0 only if every file still has its recorded hash; exit 2 otherwise (prints the differences)
Listed: the judge chain (task bank, v1.1, v1.2, exam wrapper, claim counter, Stage 2 judge), the runner and its wiring, the guarded action tool and turtlesim backend, the graph check helper, the
Stage 2 protocol draft and the tests. The custodian bridge file is NOT listed here (it lives in custody); its sha256 is recorded in the run's start record by the custodian."""
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDIES = HERE.parent
REPO = HERE.parents[2]
MANIFEST = HERE / "FREEZE_STAGE2_CANDIDATE.json"
FILES = [
    "action_dev_switch_20261118/judge.py", "action_dev_switch_20261118/judge_v1_1.py", "action_dev_switch_20261118/judge_v1_2.py",
    "exam_actions_20261121/judge_exam.py", "exam_actions_20261121/claim_counter.py", "exam_actions_20261121/judge_stage2.py", "exam_actions_20261121/action_bridge.py",
    "exam_actions_20261121/action_trace.py", "exam_actions_20261121/custodian.py", "exam_actions_20261121/custodian_fixture.py", "exam_actions_20261121/action_arms.py", "exam_actions_20261121/action_systems.py", "exam_actions_20261121/run_actions.py",
    "exam_actions_20261121/run_actions_queue.py", "exam_actions_20261121/stage2_env.py", "exam_actions_20261121/stage2_spec.py", "exam_actions_20261121/timing_report.py", "stage23_plan_20261123/graph_settle.py", "action_tool_s1_20261118/action_executor.py", "action_tool_s1_20261118/action_interface.py",
    "action_tool_s2_20261118/turtlesim_backend.py", "stage2_protocol_20261124/PROTOCOL_STAGE2_DRAFT.md", "stage2_protocol_20261124/RUNBOOK_TIMING_LIVE_CHECK_FREEZE.md", "exam_actions_20261121/start_stage2.sh",
    "exam_actions_20261121/tests/test_exam_actions.py", "exam_actions_20261121/tests/test_stage2_pieces.py", "exam_actions_20261121/tests/test_real_fixture_check.py", "exam_actions_20261121/tests/test_custody_path.py", "exam_actions_20261121/tests/test_stage2_launch.py",
    "stage23_plan_20261123/tests/test_graph_settle.py",
]


# Everything else that RUNS in a Stage 2 episode or in its analysis (found with an import-closure listing on 2026-11-24, plus the lazy imports that listing misses): the arms and the Stage 1
# harness they build on, the queue and its monitor, the frozen analyzer and analysis revision 3, the lab watcher, the ROSA baseline source (src/rosa, never edited) and the dependency lock.
FILES += [
    "action_tool_s2_20261118/tests/test_turtlesim_backend.py",
    "build_round1_20261115/answer_gate.py", "exam_arms_20261121/exam_arms.py", "fairness_errors_as_text_20261117/fair_arms.py", "name_fix_applied_20261117/namefix_rule.py",
    "residual_failures_20261115/scorer_v2.py", "small_model_harness_20261115/harness.py", "small_model_harness_20261115/pilot_score.py", "small_model_harness_20261115/run_pilot.py",
    "steady_loop_ablation_20261117/ablation_arms.py", "s0_dev_20261116/run_s0.py",
    "headroom_diagnostic_20261112/run_stage1.py", "headroom_diagnostic_20261112/run_stage3.py", "headroom_diagnostic_20261112/run_stage3b.py", "headroom_diagnostic_20261112/score_stage1.py",
    "headroom_diagnostic_20261112/stage3_fixture.py", "headroom_diagnostic_20261112/vendor/baseline_audit.py", "headroom_diagnostic_20261112/vendor/menu_policy.py",
    "headroom_diagnostic_20261112/vendor/menu_run_study.py",
    "final_exam_draft_20261118/exam_queue/queue_core.py", "final_exam_draft_20261118/exam_queue/systems.py", "final_exam_draft_20261118/exam_queue/health.py",
    "final_exam_draft_20261118/exam_queue/gpu_state.py", "final_exam_draft_20261118/exam_queue/notify.py", "final_exam_draft_20261118/exam_queue/notify_exit.py",
    "final_exam_draft_20261118/exam_queue/monitor.py", "final_exam_draft_20261118/exam_queue/commit_results.py",
    "final_exam_draft_20261118/freeze_package_20261121/analyze_primary.py",
    "analysis_rev3_20261124/analysis_rev3.py", "analysis_rev3_20261124/tests/test_analysis_rev3.py",
    "stage2_analysis_20261124/analysis_stage2.py", "stage2_analysis_20261124/tests/test_analysis_stage2.py",
    "exam_actions_20261121/lab_autostop_stage1_tier1.sh", "../../pyproject.toml", "../../uv.lock",
]
FILES += sorted(str(p.relative_to(STUDIES.parent.parent / "src")).join(["../../src/", ""]) for p in (STUDIES.parent.parent / "src" / "rosa").rglob("*.py"))   # the ROSA baseline source

CUSTODY_BRIDGE = REPO / "research/.local/heldout_custodian/stage2_candidate_20261124/action_runner_bridge.py"   # custody file: only its sha256 is recorded, never its content


def custody_bridge_digest():
    return hashlib.sha256(CUSTODY_BRIDGE.read_bytes()).hexdigest() if CUSTODY_BRIDGE.exists() else None


def digest(relative):
    return hashlib.sha256((STUDIES / relative).read_bytes()).hexdigest()


FROZEN = HERE / "FREEZE_STAGE2.json"


def untracked_files():
    """Listed files that git does not track (an ignored or new file would hash fine but could not be reproduced from the repository)."""
    tracked = set(subprocess.run(["git", "ls-files"], cwd=REPO, capture_output=True, text=True).stdout.split("\n"))
    return [f for f in FILES if os.path.relpath(STUDIES / f, REPO) not in tracked]


CORE_MODELS = ["lfm3:1.7b", "qwen3.5:9b", "gpt-oss:20b", "bonsai-2:4b"]


def ollama_state(url=None):
    """Ollama version and the digests of the four core models, read from the running server (CPU only: /api/version and /api/tags). Raises if a core model is missing."""
    import urllib.request
    url = url or os.environ.get("ROSA_OLLAMA_URL", "http://172.30.80.1:11434")
    get = lambda path: json.load(urllib.request.urlopen(url + path, timeout=15))
    digests = {m["name"]: m["digest"] for m in get("/api/tags")["models"]}
    missing = [m for m in CORE_MODELS if m not in digests]
    if missing:
        raise RuntimeError(f"core model(s) not in Ollama: {missing}")
    return dict(version=get("/api/version")["version"], digests={m: digests[m] for m in CORE_MODELS})


# ---- Dated freeze revisions (FREEZE_STAGE2_REV1.json, ...): the ONLY way a pinned file may change after the freeze, and only inside this fixed scope. The scope contains the Stage 1 analysis script and its
# test (analysis code never runs inside an episode) and the launch tests (`test_stage2_launch.py`, which is pinned; `freeze_stage2.py` itself is not a pinned file). Nothing the experiment executes (runner, arms, judges, custody interface,
# fixture, queue, scorer, specs, bridge, models) can be re-hashed by a revision: a change there needs a new freeze and a protocol revision.
REVISION_SCOPE = {
    "analysis_rev3_20261124/analysis_rev3.py", "analysis_rev3_20261124/tests/test_analysis_rev3.py", "exam_actions_20261121/tests/test_stage2_launch.py",
}


def revision_paths(frozen_path):
    return sorted(Path(frozen_path).parent.glob("FREEZE_STAGE2_REV*.json"))


def effective_hashes(manifest, frozen_path):
    """(hashes after applying the revisions in order, problems). A revision must name the exact FREEZE_STAGE2.json it belongs to, be numbered in sequence, touch only REVISION_SCOPE and start
    from the hash that is pinned at that point."""
    effective, problems = dict(manifest["files"]), []
    original = hashlib.sha256(Path(frozen_path).read_bytes()).hexdigest()
    for number, rev_path in enumerate(revision_paths(frozen_path), 1):
        rev = json.loads(rev_path.read_text())
        if rev.get("revision") != number:
            problems.append(f"{rev_path.name}: revision number {rev.get('revision')!r}, expected {number}")
        if rev.get("original_freeze_sha256") != original:
            problems.append(f"{rev_path.name}: written for a different FREEZE_STAGE2.json")
            continue
        for name, change in rev.get("changed_files", {}).items():
            if name not in REVISION_SCOPE:
                problems.append(f"{rev_path.name}: {name} is outside the analysis-only scope of a revision")
            elif effective.get(name) != change.get("from"):
                problems.append(f"{rev_path.name}: {name}: its `from` hash is not the one pinned at that point")
            else:
                effective[name] = change["to"]
    return effective, problems


def problems_for(manifest, effective=None):
    recorded = effective if effective is not None else manifest["files"]
    problems = [f"{f}: {'missing from manifest' if f not in recorded else 'hash differs'}" for f in FILES if f not in recorded or digest(f) != recorded[f]]
    problems += [f"{f}: listed in manifest but not in FILES" for f in recorded if f not in FILES]
    if manifest.get("custody_bridge_sha256") != custody_bridge_digest():
        problems.append("custody bridge file hash differs from the manifest (or the file is absent on this machine)")
    return problems


def verify_frozen(path=None):
    """(manifest, problems) for FREEZE_STAGE2.json plus its dated revisions. Used by the launcher in exam mode, for a first start and for every resume."""
    path = Path(path or FROZEN)
    if not path.exists():
        return None, ["FREEZE_STAGE2.json does not exist"]
    manifest = json.loads(path.read_text())
    effective, revision_problems = effective_hashes(manifest, path)
    return manifest, revision_problems + problems_for(manifest, effective)


def revise(reason, instruction, dry_run=False, frozen_path=None):
    """Write the next FREEZE_STAGE2_REV<n>.json recording the pinned files that changed since the freeze (or the previous revision). Refuses if any changed file is outside REVISION_SCOPE,
    if a changed file is not committed, or if nothing changed. Returns (exit code, message)."""
    frozen_path = Path(frozen_path or FROZEN)
    manifest = json.loads(frozen_path.read_text())
    effective, problems = effective_hashes(manifest, frozen_path)
    if problems:
        return 2, "existing revisions do not verify: " + "; ".join(problems)
    changed = {f: dict(**{"from": effective[f]}, to=digest(f)) for f in FILES if f in effective and digest(f) != effective[f]}
    outside = sorted(f for f in changed if f not in REVISION_SCOPE)
    if outside:
        return 2, "REFUSED: changed pinned file(s) outside the analysis-only scope (these need a new freeze, not a revision): " + ", ".join(outside)
    if not changed:
        return 2, "nothing to revise: every pinned file has its pinned hash"
    dirty = subprocess.run(["git", "status", "--porcelain", "--", *[str(STUDIES / f) for f in changed]], cwd=REPO, capture_output=True, text=True).stdout.strip()
    if dirty and not dry_run:
        return 2, "REFUSED: changed files are not committed (the revision must record committed bytes):\n" + dirty
    number = len(revision_paths(frozen_path)) + 1
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()
    record = dict(revision=number, date=time.strftime("%FT%T%z"), kind="analysis-only revision: the Stage 1 analysis script and its test, and the launch tests",
                  original_freeze_sha256=hashlib.sha256(frozen_path.read_bytes()).hexdigest(), git_head=head, reason=reason, owner_instruction=instruction,
                  changed_files=changed, scope=sorted(REVISION_SCOPE), pinned_files_unchanged=len(FILES) - len(changed),
                  effect_on_running_job="none: no changed file is executed by the Stage 2 queue process or any episode worker; the running job loaded its code before the changes and a resume verifies the revised hashes",
                  codex_verification=None)
    if dry_run:
        return 0, "DRY RUN: would write FREEZE_STAGE2_REV%d.json recording %d changed file(s): %s" % (number, len(changed), ", ".join(sorted(changed)))
    target = frozen_path.parent / f"FREEZE_STAGE2_REV{number}.json"
    target.write_text(json.dumps(record, indent=1) + "\n")
    manifest_again, remaining = verify_frozen(frozen_path)
    return (0 if not remaining else 2), f"wrote {target.name} ({len(changed)} changed file(s)); verify-frozen: " + ("VERIFIED (frozen)" if not remaining else "; ".join(remaining))


def audit(frozen_path=None):
    """Prints, for a human or Codex, how every pinned file stands: unchanged, revised inside the scope, or DIFFERS; and cross-checks the set against `git diff` since the freeze commit."""
    frozen_path = Path(frozen_path or FROZEN)
    manifest = json.loads(frozen_path.read_text())
    effective, problems = effective_hashes(manifest, frozen_path)
    revised = {f for f in FILES if manifest["files"].get(f) != effective.get(f)}
    rows = {f: ("DIFFERS" if digest(f) != effective.get(f) else "revised (in scope)" if f in revised else "unchanged") for f in FILES}
    in_git = subprocess.run(["git", "diff", "--name-only", manifest["git_head"], "HEAD", "--", *[str(STUDIES / f) for f in FILES]], cwd=REPO, capture_output=True, text=True).stdout.split()
    in_git = {os.path.relpath(REPO / p, STUDIES) for p in in_git}
    counts = {k: sum(v == k for v in rows.values()) for k in ("unchanged", "revised (in scope)", "DIFFERS")}
    print(f"freeze commit {manifest['git_head'][:8]}; revisions: {[p.name for p in revision_paths(frozen_path)]}; pinned files {len(FILES)}: {counts}")
    for f in sorted(revised):
        print(f"  revised: {f}")
    print(f"  files changed in git since the freeze commit among the pinned files: {sorted(in_git)}")
    print("  git-changed set equals the revised set:", in_git == revised, "| every revised file inside the scope:", revised <= REVISION_SCOPE, "| revision problems:", problems or "none")
    return 0 if in_git == revised and revised <= REVISION_SCOPE and not problems and not counts["DIFFERS"] else 2


def freeze(args):
    """The freeze step, after the live check, the timing episodes and the owner's approval of the protocol. Refuses unless every precondition holds; then writes FREEZE_STAGE2.json and verifies it.
      python3 freeze_stage2.py freeze --spec SPEC [--spec SPEC2 ...] --live-check-record PATH --timing-record PATH --approved-by NAME [--pool-size 14] [--skip-tests] [--dry-run]
    Several specs may be pinned (for example the 3-seed spec for the lab and the laptop and a 2-seed spec for a laptop that starts too late; the 2-seed spec is a prefix of the 3-seed one, because
    the queue orders cells by seed first). The choice among the pinned specs is made at launch and is recorded there; any spec not pinned is refused by `stage2_env`.
    --dry-run runs every check and prints what would be pinned, writes nothing and does not need --approved-by."""
    refusals = []
    specs = [args.spec] if isinstance(args.spec, str) else list(args.spec or [])
    dry_run = bool(getattr(args, "dry_run", False))
    for label, path in (("--live-check-record", args.live_check_record), ("--timing-record", args.timing_record)) + tuple(("--spec", p) for p in specs) + (() if specs else (("--spec", None),)):
        if not path or not Path(path).is_file() or Path(path).stat().st_size == 0:
            refusals.append(f"{label} must name an existing non-empty file")
    if not args.approved_by and not dry_run:
        refusals.append("--approved-by NAME (the owner's approval of the protocol) is required")
    if not CUSTODY_BRIDGE.exists():
        refusals.append("the custody bridge file is not present on this machine")
    untracked = untracked_files()
    if untracked:
        refusals.append("listed files are not tracked by git (a hash of an untracked file is not reproducible): " + ", ".join(untracked[:5]))
    dirty = subprocess.run(["git", "status", "--porcelain", "--", *[str(STUDIES / f) for f in FILES]], cwd=REPO, capture_output=True, text=True).stdout.strip()
    if dirty:
        refusals.append("listed files have uncommitted changes (commit first, so the hashed bytes are the committed bytes):\n" + dirty)
    if not refusals:
        import stage2_spec
        loaded = []
        for path in specs:
            spec = json.loads(Path(path).read_text())
            expected = stage2_spec.exam_spec(len(spec["tiers"][0]["seeds"]))
            if {k: spec.get(k) for k in expected if not k.startswith("_")} != {k: v for k, v in expected.items() if not k.startswith("_")}:
                refusals.append(f"{Path(path).name} is not the exam spec produced by stage2_spec.py")
            loaded.append((path, spec))
        if len({hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in specs}) != len(specs):
            refusals.append("the same spec was given twice")
    if not refusals and not args.skip_tests:
        run = subprocess.run(["uv", "run", "--with", "pytest", "python", "-m", "pytest", str(HERE / "tests"), "-q", "-p", "no:cacheprovider", "--deselect", str(HERE / "tests/test_real_fixture_check.py")],
                             cwd=REPO, capture_output=True, text=True, env=dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONDONTWRITEBYTECODE="1"))
        if run.returncode != 0:
            refusals.append("unit tests failed:\n" + run.stdout[-800:])
    if refusals:
        print("FREEZE REFUSED:\n- " + "\n- ".join(refusals))
        return 2
    try:
        ollama = ollama_state(args.ollama_url)
    except Exception as failure:  # noqa: BLE001
        print(f"FREEZE REFUSED:\n- the Ollama version and model digests cannot be pinned ({failure!r}); pass --ollama-url or start Ollama")
        return 2
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()
    spec_records = [dict(file=Path(p).name, sha256=hashlib.sha256(Path(p).read_bytes()).hexdigest(), seeds=sp["tiers"][0]["seeds"], cells_expected=args.pool_size * 3 * 4 * len(sp["tiers"][0]["seeds"])) for p, sp in loaded]
    if dry_run:
        print("DRY RUN: every check passed; nothing written. Would pin:")
        for r in spec_records:
            print(f"  spec {r['file']}: seeds {r['seeds']}, {r['cells_expected']} cells, sha256 {r['sha256'][:16]}...")
        print(f"  {len(FILES)} files, custody bridge {str(custody_bridge_digest())[:16]}..., Ollama {ollama['version']} with {len(ollama['digests'])} model digests, git head {head[:8]}; the approver must be named for the real freeze")
        return 0
    cells = {r["file"]: r["cells_expected"] for r in spec_records}
    manifest = dict(status="FROZEN", frozen_at=time.strftime("%FT%T%z"), ollama=ollama, git_head=head, approved_by=args.approved_by, files={f: digest(f) for f in FILES}, custody_bridge_sha256=custody_bridge_digest(),
                    specs=spec_records, spec_sha256s=[r["sha256"] for r in spec_records], spec_sha256=spec_records[0]["sha256"], pool_size_assumed=args.pool_size, cells_expected=cells,
                    live_check_record_sha256=hashlib.sha256(Path(args.live_check_record).read_bytes()).hexdigest(), timing_record_sha256=hashlib.sha256(Path(args.timing_record).read_bytes()).hexdigest(),
                    bank_digest_note="the bank digest is pinned by the custodian (provenance-v2.json) and checked by the worker")
    FROZEN.write_text(json.dumps(manifest, indent=1) + "\n")
    _, problems = verify_frozen()
    print("FROZEN, verified" if not problems else "FROZEN FILE WRITTEN BUT DOES NOT VERIFY:\n" + "\n".join(problems), f"| cells expected {cells}")
    return 0 if not problems else 2


def main():
    command = sys.argv[1] if len(sys.argv) > 1 else "verify"
    if command == "write":
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()
        MANIFEST.write_text(json.dumps(dict(status="CANDIDATE, not frozen: needs owner approval of the Stage 2 protocol", git_head_when_written=head, files={f: digest(f) for f in FILES}, custody_bridge_sha256=custody_bridge_digest(), bank_digest_note="the bank digest is pinned by the custodian (provenance-v2.json) and checked by the worker"), indent=1) + "\n")
        print(f"wrote {MANIFEST.name}: {len(FILES)} files")
        return 0
    if command == "freeze":
        import argparse
        parser = argparse.ArgumentParser(prog="freeze_stage2.py freeze")
        parser.add_argument("--spec", action="append")
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--live-check-record")
        parser.add_argument("--timing-record")
        parser.add_argument("--approved-by")
        parser.add_argument("--pool-size", type=int, default=14)
        parser.add_argument("--skip-tests", action="store_true")
        parser.add_argument("--ollama-url")
        return freeze(parser.parse_args(sys.argv[2:]))
    if command == "revise":
        import argparse
        parser = argparse.ArgumentParser(prog="freeze_stage2.py revise")
        parser.add_argument("--reason", required=True)
        parser.add_argument("--owner-instruction", required=True)
        parser.add_argument("--dry-run", action="store_true")
        args = parser.parse_args(sys.argv[2:])
        code, message = revise(args.reason, args.owner_instruction, args.dry_run)
        print(message)
        return code
    if command == "audit":
        return audit()
    if command == "verify-frozen":
        manifest, problems = verify_frozen()
        if manifest and "--check-ollama" in sys.argv:
            try:
                live = ollama_state()
                if live != manifest.get("ollama"):
                    problems.append("the running Ollama version or core-model digests differ from the freeze")
            except Exception as failure:  # noqa: BLE001
                problems.append(f"Ollama could not be read for the digest check: {failure!r}")
        print("VERIFIED (frozen)" if manifest and not problems else "\n".join(problems))
        return 0 if manifest and not problems else 2
    manifest = json.loads(MANIFEST.read_text())
    problems = problems_for(manifest)
    print("VERIFIED" if not problems else "\n".join(problems))
    return 0 if not problems else 2


if __name__ == "__main__":
    sys.exit(main())
