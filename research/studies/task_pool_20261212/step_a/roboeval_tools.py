"""The eight task tools of the hybrid RoboEval pool, built ONCE per episode and handed unchanged to every system.

Spec: ../hybrid/TOOL_SPEC.md. Semantics: ../hybrid/hybrid_runtime.py (HybridWorld). Every system (XM, XE1, XS0) receives
tools made by the same RoboEvalToolKit class from the same descriptions and schemas, so names, argument schemas,
descriptions, guards and result texts are identical by construction (tests/test_tools.py checks it).

What differs between systems is only what the existing arms already differ in: how a tool call that fails PYDANTIC
validation (wrong argument type) is handled. The tools themselves never raise: every failure is a result text
{"ok": false, "error": ...}. The agent-visible result of go_to never contains ground-truth distances; those go to the trace only.

Result text: {"ok": true, "result": <value>} or {"ok": false, "error": "<message>"}.
Guards (same for all systems): arguments are type-checked before anything moves; a failed call changes nothing in the
world; after the call budget (60 tool calls, 40 where RoboEval expects a timeout) every tool answers "call budget exhausted".
"""
import json
import time
from typing import List

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

DESCRIPTIONS = {
    "get_current_location": "Get the name of the location the robot is at now.",
    "get_all_rooms": "Get the list of all named locations the robot can go to.",
    "is_in_room": "Check whether an object or a person is in the room where the robot is now. Returns true or false. It only sees the current room.",
    "go_to": ("Drive the robot to a named location, for example \"kitchen\" or \"Arjun's office\", and wait until it has arrived. The robot really navigates, "
              "so this can take a minute. Returns the location reached, or an error if the name is unknown or the robot could not get there."),
    "ask": ("Ask a person who is in the same room as the robot a question and offer a list of options. Returns the option the person chose. "
            "Fails if nobody is in the room."),
    "say": "Say a message out loud. Be in a room with a person, or at the starting location, when you call it.",
    "pick": "Pick up an object that is in the current room. The robot can hold one object at a time.",
    "place": "Put down the object the robot is holding, in the current room.",
}
READ_TOOLS = ("get_current_location", "get_all_rooms", "is_in_room")
GUARDED_ACTIONS = ("go_to", "ask", "say", "pick", "place")
TOOL_NAMES = READ_TOOLS + GUARDED_ACTIONS


class NoArgs(BaseModel):
    pass


class EntityArgs(BaseModel):
    entity: str = Field(description="name of an object or a person, for example \"stapler\" or \"person\"")


class GoToArgs(BaseModel):
    location: str = Field(description="name of a location, one of the names returned by get_all_rooms")


class AskArgs(BaseModel):
    person: str = Field(description="who to ask, for example \"person\" or a name")
    question: str = Field(description="the question to ask")
    options: List[str] = Field(description="the answers the person can choose from (at least one)")


class SayArgs(BaseModel):
    message: str = Field(description="the message to say")


class ObjectArgs(BaseModel):
    obj: str = Field(description="name of the object")


class RoboEvalToolKit:
    def __init__(self, world, recorder, budget):
        self.world, self.recorder, self.budget = world, recorder, budget
        self.calls = 0
        self.budget_exhausted = False

    def _run(self, tool, arguments, method):
        """method is a zero-argument callable."""
        self.calls += 1
        started = time.perf_counter()
        events_before = len(self.world.events)
        if self.calls > self.budget:
            self.budget_exhausted = True
            payload = {"ok": False, "error": "call budget exhausted"}
        else:
            try:
                payload = {"ok": True, "result": method()}
            except Exception as error:   # ToolError and anything unexpected: text, never an exception
                payload = {"ok": False, "error": str(error) if type(error).__name__ == "ToolError" else f"{type(error).__name__}: {error}"}
        nav = next((e["nav"] for e in self.world.events[events_before:] if e.get("nav")), None)
        text = json.dumps(payload)
        self.recorder.add("task_tool_call", tool=tool, arguments=arguments, ok=payload["ok"], result=text, call_number=self.calls,
                          seconds=round(time.perf_counter() - started, 2), nav=nav, symbolic_location=self.world.state.robot_location,
                          holding=self.world.holding)
        return text

    def tools(self) -> List[StructuredTool]:
        w = self.world
        def make(name, schema, runner):
            return StructuredTool(name=name, description=DESCRIPTIONS[name], args_schema=schema, func=runner)
        # each runner calls self._run(tool, arguments, method); methods are zero-argument closures over the world
        return [
            make("get_current_location", NoArgs, lambda: self._run("get_current_location", {}, lambda: w.get_current_location())),
            make("get_all_rooms", NoArgs, lambda: self._run("get_all_rooms", {}, lambda: w.get_all_rooms())),
            make("is_in_room", EntityArgs, lambda entity: self._run("is_in_room", {"entity": entity}, lambda: w.is_in_room(entity))),
            make("go_to", GoToArgs, lambda location: self._run("go_to", {"location": location}, lambda: w.go_to(location))),
            make("ask", AskArgs, lambda person, question, options: self._run("ask", {"person": person, "question": question, "options": options},
                                                                              lambda: w.ask(person, question, options))),
            make("say", SayArgs, lambda message: self._run("say", {"message": message}, lambda: w.say(message))),
            make("pick", ObjectArgs, lambda obj: self._run("pick", {"obj": obj}, lambda: w.pick(obj))),
            make("place", ObjectArgs, lambda obj: self._run("place", {"obj": obj}, lambda: w.place(obj))),
        ]
