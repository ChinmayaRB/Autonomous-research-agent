"""Executor: runs ONE plan step as a small ReAct loop (think -> act -> observe).

The LLM chooses each action. Tool errors, empty results and invalid arguments
are *not* swallowed: they are fed back to the LLM as observations so it can
diagnose the problem and change approach (new query, different tool, ...).
The loop is bounded (max actions, max errors) so it can never run forever.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from .planner import Step
from .tools import Tool, ToolError, run_tool, tool_docs
from .trace import Trace

EXECUTOR_SYSTEM = (
    "You are the execution module of an autonomous agent. You work on one step at a "
    "time, make ONE tool call per reply, and always answer with a single JSON object."
)
MAX_OBS_CHARS = 2500


@dataclass
class StepResult:
    step_id: int
    description: str
    status: str                      # "done" | "failed"
    notes: str
    actions: list[dict] = field(default_factory=list)   # {tool, args, ok, error?}
    errors: int = 0
    recovered: bool = False          # had errors but still finished the step


def _observation(value: Any) -> str:
    text = value if isinstance(value, str) else json.dumps(value, default=str)
    return text if len(text) <= MAX_OBS_CHARS else text[:MAX_OBS_CHARS] + " ...[truncated]"


def run_step(llm, goal: str, assumptions: list[str], step: Step, prior_notes: list[str],
             tools: dict[str, Tool], trace: Trace,
             max_actions: int = 5, max_errors: int = 3) -> StepResult:
    scratch: list[str] = []
    actions: list[dict] = []
    errors = 0
    prior = "\n".join(prior_notes) or "(none yet)"

    for i in range(max_actions + 1):
        force = i == max_actions or errors >= max_errors
        prompt = f"""OVERALL GOAL: {goal}
ASSUMPTIONS: {'; '.join(assumptions) or 'none'}

NOTES FROM EARLIER STEPS:
{prior}

CURRENT STEP {step.id}: {step.description}

TOOLS:
{tool_docs(tools)}

ACTIONS SO FAR IN THIS STEP:
{chr(10).join(scratch) or '(none yet)'}

Reply with JSON:
{{"thought": "short reasoning about what to do next",
  "action": "<tool name> | finish | give_up",
  "args": {{}},
  "notes": ""}}

Rules:
- "args" is only for tool actions and must match the tool's signature.
- If an action returned an ERROR, diagnose it in "thought" and CHANGE your approach
  (different query wording, a different tool, a different URL). Do not repeat a failed call unchanged.
- Search snippets are short and can be wrong. For the key facts of a step, open the most relevant result with fetch_page before finishing, unless a page already failed to load.
- Search snippets are short and can be wrong. For the key facts of a step, open the most relevant result with fetch_page before finishing, unless a page already failed to load.

- Use "finish" when the step is done. Put the concrete facts you found in "notes",
  each with its source URL when you have one. Do not invent facts or URLs.
- Use "give_up" only if the step cannot be completed after trying alternatives; say what is missing in "notes"."""
        if force:
            prompt += ("\n\nACTION BUDGET EXHAUSTED: you MUST reply now with action \"finish\" "
                       "(if you have enough) or \"give_up\". No more tool calls.")

        d = llm.ask(prompt, system=EXECUTOR_SYSTEM, json_mode=True)
        d = d if isinstance(d, dict) else {}
        action, args = d.get("action"), d.get("args") or {}
        trace.log("think", step=step.id, thought=d.get("thought", ""))

        if action in ("finish", "give_up"):
            status = "done" if action == "finish" else "failed"
            notes = str(d.get("notes") or "")
            trace.log("step_end", step=step.id, status=status, errors=errors)
            return StepResult(step.id, step.description, status, notes, actions, errors,
                              recovered=(status == "done" and errors > 0))
        if force:  # asked for finish/give_up but got something else
            trace.log("step_end", step=step.id, status="failed", errors=errors,
                      reason="action budget exhausted")
            return StepResult(step.id, step.description, "failed",
                              "Step ran out of budget before producing results.",
                              actions, errors)

        trace.log("tool_call", step=step.id, tool=action, args=args)
        try:
            result = run_tool(tools, action, args)
        except ToolError as e:
            errors += 1
            actions.append({"tool": action, "args": args, "ok": False, "error": str(e)})
            scratch.append(f"{len(actions)}. {action}({json.dumps(args)}) -> ERROR: {e}")
            trace.log("tool_error", step=step.id, tool=action, error=str(e),
                      next="feeding error back to the LLM to choose a new approach")
            continue
        actions.append({"tool": action, "args": args, "ok": True})
        obs = _observation(result)
        scratch.append(f"{len(actions)}. {action}({json.dumps(args)}) -> {obs}")
        trace.log("tool_result", step=step.id, tool=action, preview=obs[:160])

    raise RuntimeError("unreachable")  # loop always returns via finish/give_up/force
