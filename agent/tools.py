"""Tools the agent can call, a registry describing them to the LLM, and a
fault injector used to demonstrate error recovery on demand.

Every tool either returns a useful value or raises ToolError with a message
that is written to help the LLM decide how to recover.
"""
from __future__ import annotations

import ast
import inspect
import operator
from dataclasses import dataclass
from datetime import date
from typing import Any, Callable


class ToolError(Exception):
    """A tool failed in a way the agent should reason about (not a crash)."""


# ---------------------------------------------------------------- fault injection
_FAULTS: dict[str, str] = {}
FAULT_MODES = ("timeout", "empty", "garbage")


def inject_failure(spec: str) -> None:
    """spec = 'tool' or 'tool:mode'. The fault fires exactly once, then clears."""
    tool, _, mode = spec.partition(":")
    mode = mode or "timeout"
    if tool not in TOOLS:
        raise ValueError(f"Unknown tool {tool!r}. Choose from: {', '.join(TOOLS)}")
    if mode not in FAULT_MODES:
        raise ValueError(f"Unknown fault mode {mode!r}. Choose from: {', '.join(FAULT_MODES)}")
    _FAULTS[tool] = mode


def _take_fault(tool: str) -> str | None:
    return _FAULTS.pop(tool, None)


# ------------------------------------------------------------------------- tools
def web_search(query: str) -> list[dict]:
    """Search the web (DuckDuckGo). Returns up to 5 results."""
    fault = _take_fault("web_search")
    if fault == "timeout":
        raise ToolError("web_search timed out after 10s (no response from search provider)")
    if fault == "empty":
        results: Any = []
    elif fault == "garbage":
        results = "<html><body>502 Bad Gateway</body></html>"
    else:
        try:
            from ddgs import DDGS

            results = DDGS(timeout=10).text(query, max_results=5)
        except Exception as e:
            raise ToolError(f"web_search failed: {e}")
    if not isinstance(results, list):
        raise ToolError("web_search returned an invalid response (expected a list of results)")
    if not results:
        raise ToolError(f"web_search returned no results for {query!r}; try different keywords")
    return [
        {"title": r.get("title"), "url": r.get("href"), "snippet": r.get("body")}
        for r in results
    ]


def fetch_page(url: str) -> str:
    """Download a web page and return its readable text (first ~4000 chars)."""
    fault = _take_fault("fetch_page")
    if fault == "timeout":
        raise ToolError(f"fetch_page timed out after 10s fetching {url}")
    if not isinstance(url, str) or not url.startswith(("http://", "https://")):
        raise ToolError(f"Invalid URL {url!r}; it must start with http:// or https://")
    import requests
    from bs4 import BeautifulSoup

    try:
        r = requests.get(url, timeout=10, headers={"User-Agent": "Mozilla/5.0 (research-agent)"})
        r.raise_for_status()
    except requests.RequestException as e:
        raise ToolError(f"Could not fetch {url}: {e}")
    soup = BeautifulSoup(r.content, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "noscript", "header"]):
        tag.decompose()
    text = " ".join(soup.get_text(" ", strip=True).split())
    if len(text) < 100:
        raise ToolError(f"Page {url} had almost no readable text (JS-only or blocked); try another source")
    return text[:4000]


_BIN_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod, ast.Pow: operator.pow,
}
_UNARY_OPS = {ast.USub: operator.neg, ast.UAdd: operator.pos}


def _eval(node: ast.AST) -> float:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) \
            and not isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        left, right = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 100:
            raise ToolError("Exponent too large (limit is 100)")
        return _BIN_OPS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return _UNARY_OPS[type(node.op)](_eval(node.operand))
    raise ToolError("Unsupported expression: only numbers and + - * / // % ** ( ) are allowed")


def calculator(expression: str) -> float:
    """Safely evaluate an arithmetic expression (no eval(), AST-based)."""
    try:
        return _eval(ast.parse(str(expression), mode="eval").body)
    except ZeroDivisionError:
        raise ToolError("Division by zero")
    except SyntaxError as e:
        raise ToolError(f"Invalid arithmetic expression {expression!r}: {e.msg}")


def current_date() -> str:
    """Today's date (ISO format). Needed for goals like 'in the last week'."""
    return date.today().isoformat()


# ---------------------------------------------------------------------- registry
@dataclass
class Tool:
    name: str
    fn: Callable[..., Any]
    description: str


TOOLS: dict[str, Tool] = {
    t.name: t
    for t in [
        Tool("web_search", web_search,
             'web_search(query: str) -> up to 5 results, each with title, url, snippet'),
        Tool("fetch_page", fetch_page,
             'fetch_page(url: str) -> readable text of a web page (first ~4000 chars)'),
        Tool("calculator", calculator,
             'calculator(expression: str) -> number; arithmetic only, e.g. "120*0.15"'),
        Tool("current_date", current_date,
             "current_date() -> today's date as YYYY-MM-DD (takes no arguments)"),
    ]
}


def tool_docs(tools: dict[str, Tool] | None = None) -> str:
    return "\n".join(f"- {t.description}" for t in (tools or TOOLS).values())


def validate_call(tools: dict[str, Tool], name: Any, args: Any) -> None:
    """Check a tool call *before* running it. Raises ToolError with a helpful message."""
    if name not in tools:
        raise ToolError(f"Unknown tool {name!r}. Available tools: {', '.join(tools)}")
    if not isinstance(args, dict):
        raise ToolError(f"'args' for {name} must be a JSON object, got {type(args).__name__}")
    try:
        inspect.signature(tools[name].fn).bind(**args)
    except TypeError as e:
        raise ToolError(f"Invalid arguments for {name}: {e}. Usage: {tools[name].description}")


def run_tool(tools: dict[str, Tool], name: str, args: dict) -> Any:
    validate_call(tools, name, args)
    try:
        return tools[name].fn(**args)
    except ToolError:
        raise
    except Exception as e:  # unexpected tool crash -> still recoverable, never silent
        raise ToolError(f"{name} crashed unexpectedly: {type(e).__name__}: {e}")
