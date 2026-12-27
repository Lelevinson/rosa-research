"""XM, XE1, XS0 with the ALFWorld tools. Same pattern as task_pool_20261212/step_a/roboeval_arms.py; the base arm classes are imported unchanged.

Rule "short tool menu" (ALFWORLD_ADAPTER.md section 3): XM offers the benchmark's own tools plus the finish tool; XE1 and XS0 keep their 47 stock tools.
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
from alfworld_tools import TOOL_NAMES  # noqa: E402

SYSTEMS = ("XM", "XS0", "XE1")


class AlfM(exam_arms.ExamArm):
    def __init__(self, recorder, context, kit):
        super().__init__("M", recorder, context, run_pilot.prompt_for("A1"))
        self.name, self.kit = "XM", kit

    def base_menu(self):
        return ["final_answer"] + list(TOOL_NAMES)          # short menu: domain tools + finish, no ROS tools

    def wrap_tools(self, tools):
        added = self.kit.tools()
        for tool in added:
            tool.handle_tool_error, tool.handle_validation_error = True, self._pydantic_text
        return super().wrap_tools(tools) + added


class AlfS0(run_pilot.StockArm):
    def __init__(self, recorder, kit):
        super().__init__("S0", recorder)
        self.name, self.kit = "XS0", kit

    def wrap_tools(self, tools):
        return list(tools) + self.kit.tools()


class AlfE1(fair_arms.ErrorsAsTextArm):
    def __init__(self, recorder, kit):
        super().__init__("E1", recorder)
        self.name, self.kit = "XE1", kit

    def wrap_tools(self, tools):
        return super().wrap_tools(tools) + [fair_arms.make_returning_errors(t, self.recorder) for t in self.kit.tools()]


def make_arm(system, recorder, context, kit):
    assert system in SYSTEMS, system
    if system == "XM":
        return AlfM(recorder, context, kit)
    return {"XS0": AlfS0, "XE1": AlfE1}[system](recorder, kit)
