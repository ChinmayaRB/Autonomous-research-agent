from agent.executor import run_step
from agent.planner import Step
from agent.tools import Tool, ToolError
from conftest import FakeLLM

STEP = Step(1, "find stuff")


def make_tools(search_fn):
    return {"web_search": Tool("web_search", search_fn, "web_search(query: str)")}


def run(llm, tools, trace, **kw):
    return run_step(llm, "goal", [], STEP, [], tools, trace, **kw)


def test_recovers_from_tool_failure_and_feeds_error_back(trace):
    calls = []

    def flaky(query):
        calls.append(query)
        if len(calls) == 1:
            raise ToolError("web_search timed out after 10s")
        return [{"title": "t", "url": "https://a.com", "snippet": "s"}]

    llm = FakeLLM([
        {"thought": "search", "action": "web_search", "args": {"query": "x"}},
        {"thought": "timeout, try a new query", "action": "web_search", "args": {"query": "y"}},
        {"thought": "enough", "action": "finish", "notes": "fact https://a.com"},
    ])
    r = run(llm, make_tools(flaky), trace)
    assert r.status == "done" and r.recovered and r.errors == 1
    assert calls == ["x", "y"]                                   # query changed after failure
    assert "ERROR: web_search timed out" in llm.prompts[1]       # error reached the LLM
    kinds = [e["kind"] for e in trace.events]
    assert "tool_error" in kinds and "tool_result" in kinds


def test_invalid_arguments_are_caught_before_running_the_tool(trace):
    ran = []
    llm = FakeLLM([
        {"action": "web_search", "args": {}},                          # missing 'query'
        {"action": "web_search", "args": {"query": "ok"}},
        {"action": "finish", "notes": "done"},
    ])
    r = run(llm, make_tools(lambda query: ran.append(query) or [{"url": "u"}]), trace)
    assert ran == ["ok"] and r.recovered
    assert "Invalid arguments" in llm.prompts[1]


def test_unknown_tool_is_an_error_observation(trace):
    llm = FakeLLM([{"action": "teleport", "args": {}}, {"action": "finish", "notes": "n"}])
    r = run(llm, make_tools(lambda query: []), trace)
    assert r.errors == 1 and r.status == "done"


def test_gives_up_after_max_errors_with_forced_decision(trace):
    def always_fails(query):
        raise ToolError("down")

    llm = FakeLLM([{"action": "web_search", "args": {"query": str(i)}} for i in range(3)]
                  + [{"action": "give_up", "notes": "search is down"}])
    r = run(llm, make_tools(always_fails), trace, max_errors=3)
    assert r.status == "failed" and r.errors == 3 and not r.recovered
    assert "ACTION BUDGET EXHAUSTED" in llm.prompts[-1]
    assert len(llm.prompts) == 4                                  # bounded: no infinite loop


def test_action_budget_is_enforced_even_if_llm_keeps_calling_tools(trace):
    llm = FakeLLM([{"action": "web_search", "args": {"query": "q"}}] * 4)
    r = run(llm, make_tools(lambda query: [{"url": "u"}]), trace, max_actions=3)
    assert r.status == "failed" and "budget" in r.notes
    assert len(llm.prompts) == 4


def test_non_dict_llm_reply_does_not_crash(trace):
    llm = FakeLLM(["garbage", {"action": "finish", "notes": "ok"}])
    # first reply is not a dict -> treated as unknown action -> error observation
    r = run(llm, make_tools(lambda query: []), trace)
    assert r.status == "done"
