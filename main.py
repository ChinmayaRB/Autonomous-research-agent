"""CLI entry point.

  python main.py "Given the company name Zerodha, produce a short competitive-landscape brief"
  python main.py "<goal>" --inject web_search:timeout     # demo failure recovery
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from agent.llm import GeminiLLM, LLMError
from agent.orchestrator import Agent
from agent.planner import PlanError
from agent.reporter import render_markdown, slugify
from agent.tools import FAULT_MODES, TOOLS, inject_failure
from agent.trace import Trace


def main() -> int:
    for stream in (sys.stdout, sys.stderr):  # avoid Windows console encoding crashes
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    p = argparse.ArgumentParser(description="Autonomous LLM research agent (Gemini)")
    p.add_argument("goal", help="High-level goal in natural language")
    p.add_argument("--inject", metavar="TOOL[:MODE]",
                   help=f"Make a tool fail once to demo recovery. TOOL in {list(TOOLS)}, "
                        f"MODE in {list(FAULT_MODES)} (default timeout)")
    p.add_argument("--max-steps", type=int, default=6)
    p.add_argument("--out-dir", default="runs")
    p.add_argument("--quiet", action="store_true", help="Do not print the live trace")
    args = p.parse_args()

    if args.inject:
        try:
            inject_failure(args.inject)
        except ValueError as e:
            p.error(str(e))

    trace = Trace(verbose=not args.quiet)
    try:
        agent = Agent(GeminiLLM(), trace=trace, max_steps=args.max_steps)
        report = agent.run(args.goal)
    except (LLMError, PlanError) as e:
        trace.log("fatal", error=str(e))
        print(f"\nAgent stopped: {e}", file=sys.stderr)
        return 1

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    stem = f"{time.strftime('%Y%m%d_%H%M%S')}_{slugify(args.goal)}"
    (out / f"{stem}_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (out / f"{stem}_report.md").write_text(render_markdown(report), encoding="utf-8")
    trace.save(out / f"{stem}_trace.json", goal=args.goal)

    print("\n" + "=" * 70 + "\nFINAL REPORT\n" + "=" * 70)
    print(render_markdown(report))
    print(f"Saved: {out / stem}_report.json / _report.md / _trace.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
