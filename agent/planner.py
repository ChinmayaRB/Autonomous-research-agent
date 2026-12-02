"""Planner: turns a high-level goal into an ordered list of steps (via the LLM).

Self-correction: if the plan comes back malformed (not JSON, no steps, too many
steps) the problem is fed back to the LLM and it is asked to fix it once.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .tools import Tool, tool_docs
from .trace import Trace

PLANNER_SYSTEM = (
    "You are the planning module of an autonomous research agent. "
    "You never answer the goal yourself; you only produce a plan. Reply with one JSON object."
)


class PlanError(RuntimeError):
    pass


@dataclass
class Step:
    id: int
    description: str


@dataclass
class Plan:
    interpretation: str
    assumptions: list[str]
    needs_clarification: bool
    clarifying_question: str
    steps: list[Step] = field(default_factory=list)


def _validate(raw, max_steps: int) -> tuple[Plan | None, str | None]:
    if not isinstance(raw, dict):
        return None, "the plan must be a JSON object"
    steps_raw = raw.get("steps")
    if not isinstance(steps_raw, list) or not steps_raw:
        return None, "'steps' must be a non-empty list"
    if len(steps_raw) > max_steps:
        return None, f"too many steps ({len(steps_raw)}); use at most {max_steps}"
    steps = []
    for i, s in enumerate(steps_raw, 1):
        desc = s.get("description") if isinstance(s, dict) else s
        if not isinstance(desc, str) or not desc.strip():
            return None, f"step {i} has no description"
        steps.append(Step(i, desc.strip()))
    assumptions = raw.get("assumptions") or []
    if isinstance(assumptions, str):
        assumptions = [assumptions]
    plan = Plan(
        interpretation=str(raw.get("interpretation", "")),
        assumptions=[str(a) for a in assumptions],
        needs_clarification=bool(raw.get("needs_clarification", False)),
        clarifying_question=str(raw.get("clarifying_question", "") or ""),
        steps=steps,
    )
    return plan, None


def make_plan(llm, goal: str, tools: dict[str, Tool], trace: Trace, max_steps: int = 6) -> Plan:
    problem = None
    for attempt in range(2):
        prompt = f"""USER GOAL: {goal}

TOOLS THE AGENT CAN USE LATER:
{tool_docs(tools)}

Produce a plan of 3 to {max_steps} concrete, ordered steps. Each step should be
something one or a few tool calls can accomplish (searching, reading a page,
calculating, comparing). The last step should be synthesising the findings.
At least one step must read a full web page with fetch_page instead of relying on search snippets.
At least one step must read a full web page with fetch_page instead of relying on search snippets.

If the goal is ambiguous or underspecified, do NOT stop: choose the most
reasonable interpretation, list it under "assumptions", and set
"needs_clarification" to true with the question you would have asked.

Reply with JSON:
{{"interpretation": "one sentence: what the goal means",
  "assumptions": ["..."],
  "needs_clarification": false,
  "clarifying_question": "",
  "steps": [{{"description": "..."}}]}}"""
        if problem:
            prompt += f"\n\nYour previous plan was rejected because {problem}. Fix it."
        raw = llm.ask(prompt, system=PLANNER_SYSTEM, json_mode=True)
        plan, problem = _validate(raw, max_steps)
        if plan:
            break
        trace.log("plan_invalid", problem=problem, action="asking the LLM to re-plan")
    else:
        raise PlanError(f"Could not obtain a valid plan: {problem}")

    trace.log("plan", interpretation=plan.interpretation)
    if plan.needs_clarification:
        trace.log("ambiguity", question=plan.clarifying_question,
                  decision="proceeding with stated assumptions", assumptions=plan.assumptions)
    elif plan.assumptions:
        trace.log("assumptions", items=plan.assumptions)
    for s in plan.steps:
        trace.log("plan_step", id=s.id, description=s.description)
    return plan
