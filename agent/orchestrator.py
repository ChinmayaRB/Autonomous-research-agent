"""Ties the pieces together: goal -> plan -> execute each step -> report."""
from __future__ import annotations

from .executor import StepResult, run_step
from .planner import make_plan
from .reporter import write_report
from .tools import TOOLS, Tool
from .trace import Trace


class Agent:
    def __init__(self, llm, tools: dict[str, Tool] | None = None, trace: Trace | None = None,
                 max_steps: int = 6):
        self.llm = llm
        self.tools = tools or TOOLS
        self.trace = trace or Trace()
        self.max_steps = max_steps

    def run(self, goal: str) -> dict:
        t = self.trace
        t.log("goal", text=goal)
        plan = make_plan(self.llm, goal, self.tools, t, self.max_steps)

        results: list[StepResult] = []
        for step in plan.steps:
            t.log("step_start", step=step.id, description=step.description)
            notes = [f"Step {r.step_id} ({r.status}): {r.notes}" for r in results]
            results.append(run_step(self.llm, goal, plan.assumptions, step, notes,
                                    self.tools, t))

        t.log("report", action="writing final structured report")
        return write_report(self.llm, goal, plan, results, t,
                            model=getattr(self.llm, "model", ""),
                            usage=getattr(self.llm, "usage", None))
