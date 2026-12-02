"""Self-evaluation: runs the agent on a small set of self-written test goals
(there is no provided dataset) and scores each report with structural checks.

  python eval.py            # runs all goals, writes runs/eval_results.json
  python eval.py --limit 2  # quick check

The checks measure *behaviour*, not factual accuracy: did it plan, use tools,
cite verifiable sources, and handle a deliberately injected failure?
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from agent.llm import GeminiLLM
from agent.orchestrator import Agent
from agent.tools import inject_failure
from agent.trace import Trace

CASES = [
    {"goal": "Given the company name Zerodha, produce a short competitive-landscape brief using public web data.",
     "inject": None},
    {"goal": "Research and summarize the top 3 developments in open-source large language models from the last week.",
     "inject": "web_search:timeout"},
    {"goal": "Plan a 3-day itinerary for Jaipur for a budget of 15000 INR for two people who like history and food; check the budget adds up.",
     "inject": "web_search:empty"},
    {"goal": "Tell me about that big Bangalore company.",   # deliberately ambiguous
     "inject": None},
]


def score(report: dict) -> dict:
    ex = report["execution"]
    findings = report["key_findings"]
    checks = {
        "has_plan_of_3plus_steps": len(report["plan"]) >= 3,
        "has_summary": bool(report["summary"].strip()),
        "has_findings": len(findings) >= 1,
        "findings_have_verified_sources": any(f.get("source") for f in findings),
        "no_hallucinated_sources_left": not any(f.get("unverified_source_removed") for f in findings),
        "used_tools": ex["tool_calls"] >= 1,
        "no_failed_steps": ex["steps_failed"] == 0,
    }
    return {"checks": checks, "passed": sum(checks.values()), "total": len(checks)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=len(CASES))
    args = ap.parse_args()

    llm = GeminiLLM()
    results = []
    for case in CASES[: args.limit]:
        print(f"\n### {case['goal']}  (inject={case['inject']})")
        if case["inject"]:
            inject_failure(case["inject"])
        try:
            report = Agent(llm, trace=Trace(verbose=False)).run(case["goal"])
            s = score(report)
            if case["inject"]:  # also verify the induced failure was actually handled
                s["checks"]["induced_failure_recovered"] = report["execution"]["steps_recovered"] >= 1
                s["passed"], s["total"] = sum(s["checks"].values()), len(s["checks"])
        except Exception as e:
            s = {"error": str(e), "passed": 0, "total": 0}
        results.append({**case, **s})
        print(f"   {s['passed']}/{s['total']} checks passed", s.get("error", ""))

    out = Path("runs/eval_results.json")
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nSaved {out}. LLM usage: {llm.usage}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
