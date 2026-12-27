"""Scratch shim (NOT a repository file) for the tier-3 ablation look. analysis_rev3.main runs unchanged except two disclosed changes:
 1. planned_pairs also takes the EX-M cells of tier 1: tier 3 holds only the three ablation arms, M itself is a tier-1 system; a pair = (task, model, seed) is the same across tiers.
 2. rows whose `supported_raw` is None lose that key before the frozen analyser (it crashes on None; see the tier-2 look)."""
import importlib.util, sys
spec = importlib.util.spec_from_file_location("analysis_rev3", "research/studies/analysis_rev3_20261124/analysis_rev3.py")
R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
TIER1 = "tier1_M_vs_E1"
orig_pairs = R.planned_pairs
def planned_pairs(snapshot, tier, primary, baseline, models):
    from collections import defaultdict
    pairs = defaultdict(dict)
    for cell in snapshot["plan"]:
        if cell["system"] in (primary, baseline) and cell["model"] in models and ((cell["tier"] == tier and cell["system"] == baseline) or (cell["tier"] == TIER1 and cell["system"] == primary)):
            pairs[cell["pair"]][cell["system"]] = cell
    return {p: v for p, v in pairs.items() if primary in v and baseline in v}
R.planned_pairs = planned_pairs
orig = R.load_analyzer
def patched():
    A = orig(); real = A.analyse
    def analyse(rows, *a, **k):
        return real([{key: v for key, v in r.items() if not (key == "supported_raw" and v is None)} for r in rows], *a, **k)
    A.analyse = analyse
    return A
R.load_analyzer = patched
sys.exit(R.main(sys.argv[1:]))
