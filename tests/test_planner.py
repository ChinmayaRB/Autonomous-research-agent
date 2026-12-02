import pytest

from agent.planner import PlanError, make_plan
from agent.tools import TOOLS
from conftest import FakeLLM

GOOD = {"interpretation": "x", "assumptions": ["a1"], "needs_clarification": False,
        "steps": [{"description": "s1"}, {"description": "s2"}, {"description": "s3"}]}


def test_valid_plan(trace):
    plan = make_plan(FakeLLM([GOOD]), "goal", TOOLS, trace)
    assert [s.id for s in plan.steps] == [1, 2, 3]
    assert plan.assumptions == ["a1"]


def test_malformed_plan_is_fed_back_and_corrected(trace):
    llm = FakeLLM([{"steps": []}, GOOD])
    plan = make_plan(llm, "goal", TOOLS, trace)
    assert len(plan.steps) == 3
    assert "rejected because" in llm.prompts[1]          # the problem was shown to the LLM
    assert any(e["kind"] == "plan_invalid" for e in trace.events)


def test_gives_up_after_second_bad_plan(trace):
    with pytest.raises(PlanError):
        make_plan(FakeLLM([{"steps": []}, "not a plan"]), "goal", TOOLS, trace)


def test_too_many_steps_rejected(trace):
    big = {"steps": [{"description": f"s{i}"} for i in range(9)]}
    llm = FakeLLM([big, GOOD])
    assert len(make_plan(llm, "goal", TOOLS, trace, max_steps=6).steps) == 3


def test_ambiguity_is_logged_not_blocking(trace):
    amb = {**GOOD, "needs_clarification": True, "clarifying_question": "Which company?"}
    plan = make_plan(FakeLLM([amb]), "that big company", TOOLS, trace)
    assert plan.needs_clarification
    assert any(e["kind"] == "ambiguity" for e in trace.events)
