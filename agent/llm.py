"""Thin wrapper around the Gemini API (google-genai SDK).

Responsibilities: JSON mode, retry with exponential backoff (rate limits,
transient errors, malformed JSON) and token accounting. Everything else in the
agent talks to the small `ask()` interface, so tests can swap in a fake LLM.
"""
from __future__ import annotations

import json
import os
import re
import time
from typing import Any


class LLMError(RuntimeError):
    """Raised when the LLM cannot produce a usable response after retries."""


def parse_json(text: str) -> Any:
    """Parse JSON from model output, tolerating ```json fences and stray prose."""
    text = (text or "").strip()
    fence = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.S)
    if fence:
        text = fence.group(1)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end > start:
            return json.loads(text[start : end + 1])
        raise


class GeminiLLM:
    def __init__(self, model: str | None = None, api_key: str | None = None,
                 retries: int = 6, temperature: float = 0.3):
        from dotenv import load_dotenv

        load_dotenv()
        key = api_key or os.getenv("GEMINI_API_KEY")
        if not key:
            raise LLMError(
                "GEMINI_API_KEY is not set. Copy .env.example to .env and add your key."
            )
        from google import genai

        self.client = genai.Client(api_key=key)
        self.model = model or os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        self.retries = retries
        self.temperature = temperature
        self.usage = {"calls": 0, "input_tokens": 0, "output_tokens": 0}

    def _track(self, resp: Any) -> None:
        meta = getattr(resp, "usage_metadata", None)
        self.usage["calls"] += 1
        if meta is not None:
            self.usage["input_tokens"] += getattr(meta, "prompt_token_count", 0) or 0
            self.usage["output_tokens"] += getattr(meta, "candidates_token_count", 0) or 0

    def ask(self, prompt: str, system: str | None = None, json_mode: bool = False) -> Any:
        from google.genai import types

        config = types.GenerateContentConfig(
            system_instruction=system,
            temperature=self.temperature,
            response_mime_type="application/json" if json_mode else "text/plain",
        )
        last_err: Exception | None = None
        for attempt in range(self.retries):
            try:
                resp = self.client.models.generate_content(
                    model=self.model, contents=prompt, config=config
                )
                self._track(resp)
                text = resp.text or ""
                return parse_json(text) if json_mode else text
            except Exception as e:  # rate limit, network, blocked output, bad JSON
                last_err = e
                time.sleep(min(5 * 2**attempt, 60))
        raise LLMError(f"LLM call failed after {self.retries} attempts: {last_err}")
