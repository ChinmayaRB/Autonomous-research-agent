"""Records the three sample run transcripts required by the assignment.

  python scripts/record_samples.py

Runs the real agent three times (normal / induced tool failure / ambiguous goal)
and saves the full console transcript plus report.json, report.md and trace.json
into runs/. Needs GEMINI_API_KEY in .env and takes a few minutes.
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "runs"

SAMPLES = [
    ("sample1_normal",
     "Given the company name Zerodha, produce a short competitive-landscape brief using public web data.",
     None),
    ("sample2_induced_failure",
     "Research and summarize the top 3 developments in open-source large language models from the last week.",
     "web_search:timeout"),
    ("sample3_ambiguous_goal",
     "Tell me about that big Bangalore company.",
     None),
]

wanted = set(sys.argv[1:])
for i, (name, goal, inject) in enumerate(SAMPLES, 1):
    if wanted and str(i) not in wanted:
        continue
    cmd = [sys.executable, "main.py", goal, "--out-dir", str(RUNS / name)]
    if inject:
        cmd += ["--inject", inject]
    print(f"\n=== {name}: {goal}" + (f"  [inject {inject}]" if inject else ""), flush=True)
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    header = f"$ python main.py {goal!r}" + (f" --inject {inject}" if inject else "") + "\n\n"
    transcript = header + proc.stdout + (("\n[stderr]\n" + proc.stderr) if proc.stderr else "")
    (RUNS / f"{name}.txt").write_text(transcript, encoding="utf-8")
    print(f"exit code {proc.returncode}; transcript -> runs/{name}.txt")
    if proc.returncode != 0:
        print(proc.stderr[-800:])
