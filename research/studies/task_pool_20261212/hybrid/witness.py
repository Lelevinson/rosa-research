"""PLACEHOLDER, not the study's file. The real file names RoboEval tasks that are kept sealed, so it is not in this release.
It exists only so that step_a/run_roboeval.py can be imported: the ALFWorld runner uses two functions from it. RoboEval itself cannot run from this copy."""


def setup_at_start(*args, **kwargs):
    raise RuntimeError("the RoboEval world is not in this release (see research/results/LEFT_OUT.md)")
