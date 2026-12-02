# Autonomous Research Agent (Gemini)

An autonomous LLM agent that takes a **high-level goal in natural language**, writes a **visible plan**, executes it **step by step with tools**, **recovers from failures**, and produces a **structured final report** (JSON + Markdown).

Every decision (the plan, which tool to call and with what arguments, how to recover from an error, what goes in the report) is made by the LLM at run time. There are no hard-coded answers, no rule tables, and no canned outputs. The goal domain is open-ended; the sample runs use *competitive-landscape briefs* and *research summaries* (Appendix A prompts).

![architecture](docs/architecture.png)

## How it works

| Stage | What happens |
|---|---|
| **1. Planner** | LLM turns the goal into 3-6 ordered steps and states its interpretation and assumptions. If the goal is ambiguous it records the clarifying question it *would* ask and proceeds with explicit assumptions. A malformed plan is sent back to the LLM to fix. |
| **2. Executor** | For each step, a ReAct loop: the LLM *thinks*, picks **one** tool call, the call is **validated** (tool exists? arguments match the signature?), then run. Results **and errors** go back to the LLM as observations, so it diagnoses and changes approach (new query, other tool, other URL). Bounded: max 5 actions and 3 errors per step. |
| **3. Reporter** | LLM writes summary, findings and gaps from its notes. Facts about the run (failures, recoveries, tool usage, tokens) are computed from real execution records, not generated. Every cited URL is checked against what the agent actually saw; invented URLs are removed. |

Tools: `web_search` (DuckDuckGo via `ddgs`, no API key), `fetch_page` (requests + BeautifulSoup), `calculator` (AST-based, no `eval`), `current_date`.

## Setup

Requires **Python 3.10+** and a free Gemini API key from [Google AI Studio](https://aistudio.google.com).

```bash
git clone <your-repo-url> && cd autonomous-research-agent
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env              # Windows: copy .env.example .env
# open .env and paste your key:  GEMINI_API_KEY=...
```

`GEMINI_MODEL` in `.env` defaults to `gemini-2.5-flash`. If your key can't access it, set any Gemini text model listed in AI Studio.

## Run

```bash
python main.py "Given the company name Zerodha, produce a short competitive-landscape brief using public web data."
```

You will see the live trace (plan → thoughts → tool calls → results), then the final report. Files are saved to `runs/`: `*_report.json`, `*_report.md`, `*_trace.json`.

### Demonstrate failure handling

`--inject TOOL[:MODE]` makes a tool fail **once** so you can watch the agent recover. Modes: `timeout` (default), `empty` (no results), `garbage` (invalid response).

```bash
python main.py "Research and summarize the top 3 developments in open-source LLMs from the last week." --inject web_search:timeout
python main.py "Summarise the top 3 developments in open-source LLMs from the last week." --inject web_search:garbage
```

### Ambiguous instruction

```bash
python main.py "Tell me about that big Bangalore company."
```

The planner flags the ambiguity (`AMBIGUITY` line in the trace), states its assumptions, and the report lists them.

### Record the sample transcripts

```bash
python scripts/record_samples.py      # writes runs/sample1_normal.txt, sample2_induced_failure.txt, sample3_ambiguous_goal.txt
```

## Tests and evaluation

```bash
pip install pytest
python -m pytest -q               # 27 tests, no API key or network needed
python eval.py                    # runs the real agent on 4 self-written goals and scores behaviour
```

- **Unit/flow tests** use a scripted fake LLM *only* to verify orchestration logic: errors are fed back to the LLM, loops are bounded, bad plans are re-requested, hallucinated sources are removed, injected faults fire once. The agent itself never uses canned responses.
- **`eval.py`** is the agent's own evaluation (no dataset was provided, so test goals are synthetic and defined in the file). It checks behaviour: ≥3-step plan, tools used, findings with verified sources, injected failure recovered.

## Project layout

```
main.py                  CLI entry point
eval.py                  behavioural evaluation on synthetic goals
agent/
  llm.py                 Gemini wrapper: JSON mode, retry + backoff, token tracking
  planner.py             goal -> plan (validated, self-correcting)
  executor.py            ReAct loop for one step, error feedback, bounds
  reporter.py            structured report, source verification, Markdown renderer
  orchestrator.py        goal -> plan -> steps -> report
  tools.py               tools, registry, argument validation, fault injector
  trace.py               live + saved execution trace
tests/                   pytest suite (27 tests)
scripts/                 record_samples.py, make_diagram.py
docs/                    architecture.png, WRITEUP.md
runs/                    sample transcripts and saved reports
```

## Assumptions, data and mocks (as required)

- **No dataset is used.** All data is fetched live through `web_search` / `fetch_page` at run time.
- **No mocked tools in the agent.** The only simulated element is the *fault injector* (`--inject`), which deliberately makes a real tool fail once to demonstrate recovery.
- The fake LLM in `tests/` exists only to test control flow and is never used by `main.py` or `eval.py`.
- Search uses DuckDuckGo through the unofficial `ddgs` package (no key needed). It can be rate-limited; the agent treats that like any other tool failure.
- In non-interactive CLI mode, ambiguity is handled by proceeding with stated assumptions rather than pausing for input.

## Known limitations

See [docs/WRITEUP.md](docs/WRITEUP.md). In short: claims are grounded in retrieved text but not independently fact-checked, the loop is sequential, and search quality depends on DuckDuckGo.
