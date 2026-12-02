"""Reporter: turns per-step notes into the final structured result.

The LLM writes the *content* (summary, findings, gaps). Facts about the run
itself (what failed, what recovered, tool usage, tokens) are computed from the
real execution records, never generated, so they cannot be hallucinated.
Every cited source URL is also checked against the text the agent actually saw.
"""
from __future__ import annotations

import json
import re

from .executor import StepResult
from .planner import Plan
from .trace import Trace

REPORTER_SYSTEM = (
    "You write accurate, concise research reports from an agent's working notes. "
    "You only use facts present in the notes. Reply with one JSON object."
)


def _normalise_findings(raw) -> list[dict]:
    out = []
    for f in raw if isinstance(raw, list) else []:
        if isinstance(f, str):
            out.append({"claim": f, "source": None})
        elif isinstance(f, dict) and f.get("claim"):
            out.append({"claim": str(f["claim"]), "source": f.get("source") or None})
    return out


def verify_sources(findings: list[dict], notes_text: str) -> int:
    """Null out any source URL the agent never actually saw. Returns how many were removed."""
    removed = 0
    for f in findings:
        src = f.get("source")
        if src and src not in notes_text:
            f["source"], f["unverified_source_removed"] = None, True
            removed += 1
    return removed


def write_report(llm, goal: str, plan: Plan, results: list[StepResult], trace: Trace,
                 model: str = "", usage: dict | None = None) -> dict:
    notes_text = "\n".join(f"Step {r.step_id} [{r.status}]: {r.notes}" for r in results)
    prompt = f"""GOAL: {goal}
INTERPRETATION: {plan.interpretation}
ASSUMPTIONS: {'; '.join(plan.assumptions) or 'none'}

WORKING NOTES (status per step):
{notes_text}

Write the final report as JSON:
{{"summary": "3-5 sentence answer to the goal",
  "key_findings": [{{"claim": "...", "source": "URL taken from the notes, or null"}}],
  "gaps": ["things the goal needed that the notes could not support"]}}

Rules: use only facts in the notes; never invent URLs; if a step failed or the notes
are thin, say so under "gaps" instead of filling in from memory."""
    raw = None
    for _ in range(2):
        raw = llm.ask(prompt, system=REPORTER_SYSTEM, json_mode=True)
        if isinstance(raw, dict) and raw.get("summary"):
            break
        trace.log("report_invalid", action="asking the LLM to rewrite the report")
        prompt += "\n\nYour previous reply was missing a non-empty 'summary'. Return the full JSON again."
    raw = raw if isinstance(raw, dict) else {}

    findings = _normalise_findings(raw.get("key_findings"))
    removed = verify_sources(findings, notes_text)
    if removed:
        trace.log("verify", removed_unverified_sources=removed)

    failures = []
    for r in results:
        for a in r.actions:
            if not a["ok"]:
                failures.append({
                    "step": r.step_id, "tool": a["tool"], "error": a["error"],
                    "outcome": "step recovered" if r.status == "done" else "step failed",
                })
    all_actions = [a for r in results for a in r.actions]
    return {
        "goal": goal,
        "interpretation": plan.interpretation,
        "assumptions": plan.assumptions,
        "summary": str(raw.get("summary", "(the LLM returned no summary)")),
        "key_findings": findings,
        "gaps": [str(g) for g in (raw.get("gaps") or [])],
        "plan": [{"id": r.step_id, "description": r.description, "status": r.status,
                  "recovered_from_errors": r.recovered} for r in results],
        "failures_and_recovery": failures,
        "execution": {
            "model": model,
            "tool_calls": len(all_actions),
            "tool_errors": sum(1 for a in all_actions if not a["ok"]),
            "steps_recovered": sum(1 for r in results if r.recovered),
            "steps_failed": sum(1 for r in results if r.status == "failed"),
            "tools_used": sorted({a["tool"] for a in all_actions if a["ok"]}),
            "duration_s": trace.duration,
            "llm_usage": usage or {},
        },
    }


def render_markdown(report: dict) -> str:
    L = [f"# Agent Report", "", f"**Goal:** {report['goal']}", "",
         f"**Interpretation:** {report['interpretation']}"]
    if report["assumptions"]:
        L += ["", "**Assumptions:**"] + [f"- {a}" for a in report["assumptions"]]
    L += ["", "## Summary", "", report["summary"], "", "## Key Findings", ""]
    for f in report["key_findings"] or []:
        L.append(f"- {f['claim']}" + (f" ([source]({f['source']}))" if f.get("source") else ""))
    if not report["key_findings"]:
        L.append("- (none)")
    if report["gaps"]:
        L += ["", "## Gaps / Not Found", ""] + [f"- {g}" for g in report["gaps"]]
    L += ["", "## What I Did and Why", ""]
    for p in report["plan"]:
        tag = "done" if p["status"] == "done" else "FAILED"
        extra = ", recovered from errors" if p["recovered_from_errors"] else ""
        L.append(f"{p['id']}. {p['description']} — _{tag}{extra}_")
    L += ["", "## Failures and Recovery", ""]
    if report["failures_and_recovery"]:
        for f in report["failures_and_recovery"]:
            L.append(f"- Step {f['step']}, `{f['tool']}`: {f['error']} → **{f['outcome']}**")
    else:
        L.append("- No tool failures occurred in this run.")
    e = report["execution"]
    L += ["", "## Run Statistics", "",
          f"- Model: `{e['model']}` · Duration: {e['duration_s']}s",
          f"- Tool calls: {e['tool_calls']} ({e['tool_errors']} errors) · Tools used: {', '.join(e['tools_used']) or 'none'}",
          f"- LLM usage: {json.dumps(e['llm_usage'])}", ""]
    return "\n".join(L)


def slugify(text: str, limit: int = 40) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:limit] or "run"
