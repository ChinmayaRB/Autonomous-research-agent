import pytest

from agent import tools
from agent.tools import (TOOLS, ToolError, calculator, current_date, inject_failure,
                         run_tool, validate_call, web_search)


def test_calculator_basic():
    assert calculator("2+3*4") == 14
    assert calculator("(120*0.15)") == pytest.approx(18)


@pytest.mark.parametrize("expr", ["__import__('os').system('ls')", "2 +", "1/0", "9**9**9", "abc"])
def test_calculator_rejects_bad_input(expr):
    with pytest.raises(ToolError):
        calculator(expr)


def test_current_date_is_iso():
    assert len(current_date()) == 10 and current_date()[4] == "-"


def test_validate_call_unknown_tool_and_bad_args():
    with pytest.raises(ToolError, match="Unknown tool"):
        validate_call(TOOLS, "teleport", {})
    with pytest.raises(ToolError, match="Invalid arguments"):
        validate_call(TOOLS, "web_search", {})            # missing 'query'
    with pytest.raises(ToolError, match="Invalid arguments"):
        validate_call(TOOLS, "calculator", {"expr": "1"})  # wrong arg name
    with pytest.raises(ToolError, match="JSON object"):
        validate_call(TOOLS, "calculator", "1+1")
    validate_call(TOOLS, "current_date", {})               # no args is valid


@pytest.mark.parametrize("mode", ["timeout", "empty", "garbage"])
def test_injected_faults_raise_tool_error_once(mode):
    inject_failure(f"web_search:{mode}")
    with pytest.raises(ToolError):
        web_search("anything")
    assert "web_search" not in tools._FAULTS     # fault clears itself after firing


def test_inject_failure_validates_spec():
    with pytest.raises(ValueError):
        inject_failure("nope")
    with pytest.raises(ValueError):
        inject_failure("web_search:explode")


def test_run_tool_wraps_unexpected_crash():
    boom = tools.Tool("boom", lambda: 1 / 0, "boom()")
    with pytest.raises(ToolError, match="crashed unexpectedly"):
        run_tool({"boom": boom}, "boom", {})
