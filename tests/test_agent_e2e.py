import json

from agent.orchestrator import Agent
from agent.reporter import render_markdown, verify_sources
from agent.tools import Tool, ToolError
from conftest import FakeLLM


def test_end_to_end_with_failure_recovery_and_source_verification(trace):
    state = {"n": 0}

    def search(query):
        state["n"] += 1
        if state["n"] == 1:
            raise ToolError("web_search timed out after 10s")
        return [{"title": "T", "url": "https://real.example/page", "snippet": "s"}]

    tools = {"web_search": Tool("web_search", search, "web_search(query: str)"),
             "calculator": Tool("calculator", lambda expression: 4, "calculator(expression: str)")}

    llm = FakeLLM([
        # planner
        {"interpretation": "brief", "assumptions": ["india"], "needs_clarification": False,
         "steps": [{"description": "search"}, {"description": "synthesise"}]},
        # step 1: fail, retry, finish
        {"thought": "go", "action": "web_search", "args": {"query": "a"}},
        {"thought": "retry", "action": "web_search", "args": {"query": "b"}},
        {"thought": "done", "action": "finish", "notes": "Fact from https://real.example/page"},
        # step 2: finish straight away
        {"thought": "synth", "action": "finish", "notes": "combined"},
        # reporter: one real source, one hallucinated source
        {"summary": "S", "key_findings": [
            {"claim": "real", "source": "https://real.example/page"},
            {"claim": "made up", "source": "https://invented.example"}], "gaps": []},
    ])
    report = Agent(llm, tools=tools, trace=trace).run("goal")

    assert report["execution"]["tool_errors"] == 1
    assert report["execution"]["steps_recovered"] == 1
    assert report["failures_and_recovery"][0]["outcome"] == "step recovered"
    assert report["key_findings"][0]["source"] == "https://real.example/page"
    assert report["key_findings"][1]["source"] is None            # hallucinated URL removed
    json.dumps(report)                                            # serialisable
    md = render_markdown(report)
    for section in ("## Summary", "## Key Findings", "## What I Did and Why",
                    "## Failures and Recovery"):
        assert section in md


def test_report_is_retried_when_summary_missing(trace):
    llm = FakeLLM([
        {"steps": [{"description": "a"}, {"description": "b"}, {"description": "c"}]},
        {"action": "finish", "notes": "n"}, {"action": "finish", "notes": "n"},
        {"action": "finish", "notes": "n"},
        {"key_findings": []},                                       # bad report
        {"summary": "ok", "key_findings": [], "gaps": ["x"]},       # fixed report
    ])
    assert Agent(llm, tools={}, trace=trace).run("g")["summary"] == "ok"


def test_verify_sources_helper():
    f = [{"claim": "c", "source": "https://x"}, {"claim": "d", "source": None}]
    assert verify_sources(f, "nothing here") == 1
