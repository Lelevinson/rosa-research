"""Small example: one question to ROSA-Lite, ROSA-tuned or original ROSA.

Without a GPU, a model or a robot (a scripted model and three made-up ROS nodes show what the four parts of ROSA-Lite do):
  uv run python examples/rosa_lite_example.py

With a local model and a running ROS 2 system (for example: ros2 run turtlesim turtlesim_node):
  export ROSA_OLLAMA_URL=http://localhost:11434
  uv run python examples/rosa_lite_example.py --model qwen3.5:9b --question "Which nodes are running? Return JSON with key nodes."

ROS 2 must be sourced in both cases, because ROSA imports it. Every system may only read: the study's guard rejects any other ROS command.
"""
import argparse
import json
import sys
from pathlib import Path

STUDIES = Path(__file__).resolve().parents[1] / "research" / "studies"
for folder in ("exam_arms_20261121", "fairness_errors_as_text_20261117", "small_model_harness_20261115"):
    sys.path.insert(0, str(STUDIES / folder))

import exam_arms  # noqa: E402
import fair_arms  # noqa: E402
import run_pilot  # noqa: E402
from langchain_core.language_models import BaseChatModel  # noqa: E402
from langchain_core.messages import AIMessage  # noqa: E402
from langchain_core.outputs import ChatGeneration, ChatResult  # noqa: E402

DEMO_QUESTION = "Which node is the camera? Return JSON with key node."
DEMO_NODES = "/lab/camera\n/lab/arm\n/lab/gripper"


class PrintingRecorder:
    """Prints the parts of a run that show what the system does. It has the `add` method the study code expects."""
    def add(self, kind, **values):
        if kind == "model_start":
            print(f"\nrequest to the model: {len(values['messages'])} messages, {len(values['schemas'])} tools offered")
        elif kind == "model_end":
            for call in values["message"]["tool_calls"]:
                print(f"  model calls {call['name']}({json.dumps(call['args'])})")
        elif kind == "tool_end":
            print(f"  tool result: {str(values['output'])[:300]}")
        elif kind == "ros_start":
            print(f"  ROS command: {' '.join(values['command'])}")


class ScriptedModel(BaseChatModel):
    """Stands in for a language model: a wrong argument, a correct call, then a short name as the answer."""
    replies: list

    @property
    def _llm_type(self):
        return "scripted"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        reply = self.replies.pop(0)
        if isinstance(reply, str):
            message = AIMessage(content=reply)
        else:
            name, arguments = reply
            message = AIMessage(content="", tool_calls=[dict(name=name, args=arguments, id=f"call_{len(self.replies)}")])
        return ChatResult(generations=[ChatGeneration(message=message)])


def make_system(name, recorder, question):
    if name == "original":
        return run_pilot.make_arm("S0", recorder, {})
    if name == "tuned":
        return fair_arms.make_arm("E1", recorder, {})
    task = dict(id="example", floor=None, request=question)
    return exam_arms.make_arm("M", recorder, dict(env="stage3", task=task, ns="/"))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--system", choices=("lite", "tuned", "original"), default="lite")
    parser.add_argument("--model", help="name of an Ollama model; without it a scripted model is used")
    parser.add_argument("--question", default=DEMO_QUESTION)
    options = parser.parse_args()

    recorder = PrintingRecorder()
    if options.model:
        model = run_pilot.build_chat_model(options.model, temperature=0.7, seed=1)
        run_pilot.ros2.execute_ros_command = run_pilot.guarded_native(recorder)
    else:
        if options.question != DEMO_QUESTION:
            parser.error("the scripted model knows only the built-in question; add --model for your own")
        # Only ROSA-Lite has the finish tool; the other two systems end with plain text.
        finish = ("final_answer", {"answer": {"node": "camera"}}) if options.system == "lite" else '{"node": "camera"}'
        model = ScriptedModel(replies=[("ros2_node_list", {"blacklist": ""}), ("ros2_node_list", {}), finish])
        run_pilot.ros2.execute_ros_command = lambda command, *args, **kwargs: (True, DEMO_NODES)

    system = make_system(options.system, recorder, options.question)
    traced = run_pilot.ArmTracedModel(holder={"model": model}, recorder=recorder, options={}, arm=system)
    agent = run_pilot.PilotROSA(traced, system)
    callbacks = [run_pilot.ToolRecorder(recorder)]
    print("question:", options.question)
    try:
        result = agent._ROSA__executor.invoke({"input": options.question, "chat_history": []}, config={"callbacks": callbacks})
    except Exception as error:
        print(f"\nTHE RUN ENDED WITH AN ERROR, without an answer: {type(error).__name__}: {str(error)[:300]}")
    else:
        print("\nanswer:", result["output"])
    finally:
        system.close()


if __name__ == "__main__":
    main()
