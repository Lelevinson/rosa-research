"""ALFWorld game client and the 12 ALFWorld tools. Spec: ALFWORLD_ADAPTER.md (frozen 2026-12-19).

AlfworldGame talks to alfworld_server.py (separate ALFWorld environment) over a pipe. AlfworldToolKit builds the tools ONCE per episode and hands the
same objects to every system, so names, schemas, descriptions and results are identical by construction. Every tool returns the game's text.
"""
import json
import os
import subprocess
import time
from pathlib import Path
from typing import List

from langchain_core.tools import StructuredTool
from pydantic import Field, create_model

HERE = Path(__file__).resolve().parent
STEP_BUDGET = 40


class AlfworldGame:
    def __init__(self):
        self.process = subprocess.Popen([str(HERE / ".venv-alfworld/bin/python"), "-B", str(HERE / "alfworld_server.py")], stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=dict(os.environ, ALFWORLD_DATA=str(HERE / "data")))

    def call(self, **request):
        self.process.stdin.write(json.dumps(request) + "\n")
        self.process.stdin.flush()
        line = self.process.stdout.readline()
        if not line:
            raise RuntimeError("ALFWorld server ended unexpectedly")
        reply = json.loads(line)
        if "error" in reply:
            raise RuntimeError("ALFWorld server error: " + reply["error"])
        return reply

    def reset(self, game_file):
        return self.call(op="reset", game_file=game_file)

    def step(self, command):
        return self.call(op="step", command=command)

    def close(self):
        try:
            self.process.stdin.write(json.dumps({"op": "quit"}) + "\n")
            self.process.stdin.flush()
            self.process.wait(timeout=10)
        except Exception:  # noqa: BLE001
            self.process.kill()


# (tool name, argument names, command template, description)
TOOL_TABLE = [
    ("go_to", ("receptacle",), "go to {receptacle}", "Go to a receptacle or surface such as 'desk 1' or 'fridge 1'. Returns what you see there."),
    ("open_receptacle", ("receptacle",), "open {receptacle}", "Open a closed receptacle such as 'drawer 1'. Returns what is inside."),
    ("close_receptacle", ("receptacle",), "close {receptacle}", "Close an open receptacle."),
    ("take", ("obj", "receptacle"), "take {obj} from {receptacle}", "Pick up an object, for example obj 'apple 1' from receptacle 'countertop 1'. You can hold one object at a time."),
    ("put", ("obj", "receptacle"), "move {obj} to {receptacle}",   # CORRECTED 2026-12-20: this game version's command is `move X to Y`; `put X in/on Y` is never accepted
     "Put the object you hold into or onto a receptacle."),
    ("use", ("obj",), "use {obj}", "Use an object, for example turn on 'desklamp 1'."),
    ("clean", ("obj", "receptacle"), "clean {obj} with {receptacle}", "Clean the object you hold with a receptacle such as 'sinkbasin 1'."),
    ("heat", ("obj", "receptacle"), "heat {obj} with {receptacle}", "Heat the object you hold with a receptacle such as 'microwave 1'."),
    ("cool", ("obj", "receptacle"), "cool {obj} with {receptacle}", "Cool the object you hold with a receptacle such as 'fridge 1'."),
    ("examine", ("obj",), "examine {obj}", "Look closely at an object or receptacle."),
    ("look", (), "look", "Look around the room you are in."),
    ("inventory", (), "inventory", "Check what you are holding."),
]
TOOL_NAMES = tuple(row[0] for row in TOOL_TABLE)
ARGUMENT_HELP = {"receptacle": "name of a receptacle or surface exactly as written in the observations, for example 'drawer 1'",
                 "obj": "name of an object exactly as written in the observations, for example 'apple 1'"}


def _schema(name, argument_names):
    return create_model(f"{name}_args", **{a: (str, Field(description=ARGUMENT_HELP[a])) for a in argument_names})


class AlfworldToolKit:
    def __init__(self, game, recorder, budget=STEP_BUDGET):
        self.game, self.recorder, self.budget = game, recorder, budget
        self.steps = 0
        self.done = False
        self.won = False
        self.invalid_actions = 0      # "Nothing happens." answers
        self.commands = []

    def act(self, tool, arguments, command):
        started = time.perf_counter()
        if self.done:
            text = "Episode is over."
        elif self.steps >= self.budget:
            text = "Step budget used up."
        else:
            reply = self.game.step(command)
            self.steps += 1
            self.done, self.won = reply["done"], reply["won"]
            text = reply["observation"].strip()
            if text.startswith("Nothing happens"):
                self.invalid_actions += 1
            if self.done:
                text += " Episode finished."
            self.commands.append(command)
        self.recorder.add("task_tool_call", tool=tool, arguments=arguments, ok=True, result=text, command=command, call_number=self.steps,
                          seconds=round(time.perf_counter() - started, 2), game_done=self.done, game_won=self.won)
        return text

    def tools(self) -> List[StructuredTool]:
        def make(name, argument_names, template, description):
            def run(**kwargs):
                return self.act(name, kwargs, template.format(**kwargs))
            return StructuredTool(name=name, description=description, args_schema=_schema(name, argument_names), func=run)
        return [make(*row) for row in TOOL_TABLE]
