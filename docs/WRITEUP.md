# Write-up: Autonomous Research Agent

## What it does
Given a natural-language goal, the agent plans, executes steps with tools (web search, page fetch, calculator, date), recovers from failures, and emits a structured JSON + Markdown report. Everything substantive is decided by Gemini at run time; there are no rules or canned outputs.

## Design decisions
- **Own loop, no framework.** The agent is under 800 lines on the raw Gemini SDK. LangGraph/CrewAI would hide exactly what the rubric rewards (planning trace, tool orchestration, error handling), and a small loop is easier to test and explain.
- **Plan first, then ReAct per step.** A separate planning call produces a legible plan (and states assumptions for ambiguous goals). Each step then runs a bounded think → validate → act → observe loop, which lets the model use several tools per step.
- **Errors are observations, not exceptions.** Tool failures, empty or garbage responses and invalid arguments are returned to the LLM, which decides how to recover (rephrase, switch tool, give up). The *bounds* (5 actions, 3 errors per step, forced finish/give-up) are code, because an LLM should not be trusted to stop itself.
- **Validate before acting.** Tool calls are checked against the function signature before running, which catches malformed LLM output cheaply.
- **Trust the run, not the model, for facts about the run.** Failures, recoveries, tool counts and tokens in the report are computed from execution records. Cited URLs are checked against text the agent actually retrieved; unsupported ones are removed.
- **Testability.** The LLM is a one-method interface, so 27 tests verify control flow with a scripted fake, without an API key or network.

## Limitations
- Claims are grounded in retrieved text but **not independently fact-checked**; a wrong or biased source flows into the report.
- Search is DuckDuckGo via an unofficial package: results vary and it can be rate-limited. Pages that need JavaScript return little text.
- Steps run sequentially; the plan is fixed after the first call (no mid-run re-planning).
- Context is passed as short per-step notes, so detail from long pages can be lost.
- Ambiguity is resolved by stated assumptions rather than asking the user.
- LLM behaviour is non-deterministic; `eval.py` checks behaviour on four goals, not quality at scale.

## With more time
1. **Re-planning:** let the executor trigger a revised plan when a step fails or findings contradict assumptions.
2. **Verification pass:** a separate LLM call that checks each claim against its cited page text.
3. **Better evaluation:** an LLM-as-judge with a rubric plus repeated runs to measure variance and failure rate.
4. **Parallel steps** and caching of fetched pages; a pluggable search provider (Tavily/Brave) as fallback.
5. **Interactive clarification** and a small web UI streaming the trace.
