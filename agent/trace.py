"""Execution trace: every plan step, thought, tool call, error and recovery.

Printed live (this is the visible planning/execution trace) and saved as JSON.
"""
from __future__ import annotations

import json
import time
from pathlib import Path


class Trace:
    def __init__(self, verbose: bool = True):
        self.events: list[dict] = []
        self.verbose = verbose
        self._t0 = time.time()

    def log(self, kind: str, **data) -> None:
        event = {"t": round(time.time() - self._t0, 2), "kind": kind, **data}
        self.events.append(event)
        if self.verbose:
            body = " | ".join(f"{k}={self._short(v)}" for k, v in data.items())
            print(f"[{event['t']:6.1f}s] {kind.upper():<11} {body}", flush=True)

    @staticmethod
    def _short(value, limit: int = 220) -> str:
        s = value if isinstance(value, str) else json.dumps(value, default=str)
        s = " ".join(s.split())
        return s if len(s) <= limit else s[: limit - 3] + "..."

    @property
    def duration(self) -> float:
        return round(time.time() - self._t0, 1)

    def save(self, path: Path, **extra) -> None:
        path.write_text(
            json.dumps({**extra, "events": self.events}, indent=2, default=str),
            encoding="utf-8",
        )
