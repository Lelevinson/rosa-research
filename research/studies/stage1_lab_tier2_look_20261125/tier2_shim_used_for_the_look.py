"""Scratch shim (NOT a repository file): runs analysis_rev3.main unchanged, except that rows whose `supported_raw` is None have that key removed before the frozen analyze_primary.analyse sees them.
Reason: the frozen analyser tests only for the KEY, then fails on None (MT rows carry no raw-answer score). Removing the key gives the frozen analyser's own 'name_fix_both_ways: not available' path."""
import importlib.util, sys
spec = importlib.util.spec_from_file_location("analysis_rev3", "research/studies/analysis_rev3_20261124/analysis_rev3.py")
R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
orig = R.load_analyzer
def patched():
    A = orig(); real = A.analyse
    def analyse(rows, *a, **k):
        return real([{key: v for key, v in r.items() if not (key == "supported_raw" and v is None)} for r in rows], *a, **k)
    A.analyse = analyse
    return A
R.load_analyzer = patched
sys.exit(R.main(sys.argv[1:]))
