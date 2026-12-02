import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from agent.trace import Trace


class FakeLLM:
    """Scripted stand-in for Gemini. Replays queued replies and records every prompt.

    It is used ONLY to test the orchestration logic (control flow, error feedback,
    bounds). The real agent never uses canned answers.
    """
    model = "fake"
    usage = {"calls": 0}

    def __init__(self, replies):
        self.replies = list(replies)
        self.prompts = []

    def ask(self, prompt, system=None, json_mode=False):
        self.prompts.append(prompt)
        self.usage["calls"] += 1
        if not self.replies:
            raise AssertionError("FakeLLM ran out of scripted replies")
        return self.replies.pop(0)


@pytest.fixture
def trace():
    return Trace(verbose=False)
