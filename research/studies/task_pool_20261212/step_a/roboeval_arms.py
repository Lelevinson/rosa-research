"""The three acting systems with the hybrid RoboEval task tools. Pattern copied from stage3_nav2_20261124/nav_arms.py and
exam_actions_20261121/action_arms.py (read, copied, NOT edited; the frozen Stage 3 worktree is untouched).

  XM   method M = exam_arms.ExamArm (12 read tools + final_answer, errors as text, name fix)  + the 8 task tools
  XE1  arm E1 = fair_arms.ErrorsAsTextArm (47 stock tools, deconflicted prompt, errors as text) + the same 8 task tools
  XS0  arm S0 = run_pilot.StockArm (47 stock tools, verbatim ROSA prompt, stock executor)       + the same 8 task tools

The base classes are imported unmodified from their source study folders. Each system keeps its own loop, prompt, menu
and error handling; the task tools come from one RoboEvalToolKit and are identical objects in type, name, schema, description.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDIES = HERE.parent.parent
for folder in ("action_tool_s1_20261118", "action_tool_s2_20261118", "exam_arms_20261121", "small_model_harness_20261115",
               "residual_failures_20261115", "fairness_errors_as_text_20261117"):
    sys.path.insert(0, str(STUDIES / folder))
sys.path.insert(0, str(HERE))

import exam_arms  # noqa: E402
import fair_arms  # noqa: E402
import run_pilot  # noqa: E402
from roboeval_tools import TOOL_NAMES  # noqa: E402

SYSTEMS = ("XM", "XS0", "XE1")


class RoboM(exam_arms.ExamArm):
    """M with the task tools offered next to its 12 read tools and the finish tool; errors of the added tools come back as text like every M error."""
    def __init__(self, recorder, context, kit):
        super().__init__("M", recorder, context, run_pilot.prompt_for("A1"))
        self.name, self.kit = "XM", kit

    def base_menu(self):
        return list(super().base_menu()) + list(TOOL_NAMES)

    def wrap_tools(self, tools):
        added = self.kit.tools()
        for tool in added:
            tool.handle_tool_error, tool.handle_validation_error = True, self._pydantic_text
        return super().wrap_tools(tools) + added


class RoboS0x(run_pilot.StockArm):
    """S0 + the same tools; stock executor: no error handler is added (a validation error is the stock behaviour of this arm)."""
    def __init__(self, recorder, kit):
        super().__init__("S0", recorder)
        self.name, self.kit = "XS0", kit

    def wrap_tools(self, tools):
        return list(tools) + self.kit.tools()


class RoboE1x(fair_arms.ErrorsAsTextArm):
    """E1 + the same tools, returned errors as in E1 (its own wrapper is applied to the added tools too)."""
    def __init__(self, recorder, kit):
        super().__init__("E1", recorder)
        self.name, self.kit = "XE1", kit

    def wrap_tools(self, tools):
        return super().wrap_tools(tools) + [fair_arms.make_returning_errors(t, self.recorder) for t in self.kit.tools()]


def make_arm(system, recorder, context, kit):
    assert system in SYSTEMS, system
    if system == "XM":
        return RoboM(recorder, context, kit)
    return {"XS0": RoboS0x, "XE1": RoboE1x}[system](recorder, kit)
