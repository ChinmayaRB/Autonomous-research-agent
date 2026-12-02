"""Generates docs/architecture.png  (python scripts/make_diagram.py; needs matplotlib)."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUT = Path(__file__).resolve().parent.parent / "docs" / "architecture.png"
fig, ax = plt.subplots(figsize=(16, 9.5))
ax.set_xlim(0, 16); ax.set_ylim(0, 9.5); ax.axis("off")

BLUE, GREEN, ORANGE, GREY, PURPLE = "#dbe9ff", "#dcf5e3", "#ffe8cc", "#eeeeee", "#ecdfff"


def box(x, y, w, h, text, color, size=10, bold=False, ls="-"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12",
                                fc=color, ec="#333", lw=1.4, ls=ls))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size,
            fontweight="bold" if bold else "normal", linespacing=1.4)


def arrow(p1, p2, text=None, rad=0.0, color="#222", ls="-", tpos=None, size=8.5):
    ax.annotate("", xy=p2, xytext=p1, arrowprops=dict(
        arrowstyle="-|>", color=color, lw=1.6, ls=ls, connectionstyle=f"arc3,rad={rad}"))
    if text:
        tx, ty = tpos or ((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2 + 0.18)
        ax.text(tx, ty, text, ha="center", va="bottom", fontsize=size, color=color,
                style="italic")


ax.text(8, 9.2, "Autonomous Research Agent: architecture and control flow", ha="center",
        fontsize=16, fontweight="bold")

# LLM bar
box(3.0, 8.15, 12.7, 0.65, "Gemini API (google-genai) · JSON mode · retry with exponential backoff · token tracking",
    PURPLE, 10, True)

# main flow
box(0.3, 4.6, 2.1, 1.3, "User goal\n(natural language)\nCLI: main.py", GREY, 10, True)
box(3.0, 4.6, 2.8, 1.3, "1. PLANNER\nLLM → JSON plan: interpretation,\nassumptions, 3-6 steps\n(re-plans if plan is invalid)", BLUE, 9, True)
arrow((2.4, 5.25), (3.0, 5.25))
arrow((5.8, 5.25), (6.5, 5.25), "plan", tpos=(6.15, 5.35))

# executor container
ax.add_patch(FancyBboxPatch((6.5, 1.9), 5.8, 5.9, boxstyle="round,pad=0.02,rounding_size=0.2",
                            fc="#fbfbf3", ec="#333", lw=1.8))
ax.text(9.4, 7.5, "2. EXECUTOR: ReAct loop, run once per plan step", ha="center",
        fontsize=11, fontweight="bold")
box(6.75, 6.1, 4.9, 1.0, "a) THINK: LLM picks next action\nthought + tool/args | finish | give_up", BLUE, 9.5)
box(6.75, 4.8, 4.9, 0.9, "b) VALIDATE call: tool exists?\nargs match its signature?", ORANGE, 9.5)
box(6.75, 3.3, 4.9, 1.1, "c) ACT: run tool\nweb_search · fetch_page · calculator · current_date", GREEN, 9.5)
arrow((9.2, 6.1), (9.2, 5.7))
arrow((9.2, 4.8), (9.2, 4.4))
# feedback loop (observation / error): drawn along the right margin, clear of the boxes
ax.plot([11.65, 12.0, 12.0], [3.85, 3.85, 6.6], color="#b03030", lw=1.8)
ax.annotate("", xy=(11.65, 6.6), xytext=(12.0, 6.6),
            arrowprops=dict(arrowstyle="-|>", color="#b03030", lw=1.8))
ax.text(6.65, 2.55, "OBSERVATION or ERROR is fed back to the LLM,\nwhich diagnoses it and changes approach\n"
        "(new query, other tool, new URL).\nBounded: max 5 actions, 3 errors per step.",
        ha="left", va="center", fontsize=8.6, color="#b03030", style="italic", linespacing=1.35)

# fault injector
box(9.6, 0.95, 2.7, 0.65, "Fault injector (--inject)\ntimeout · empty · garbage", ORANGE, 8.3, ls="--")
arrow((11.0, 1.6), (11.0, 3.3), ls="--", color="#c06000")

# reporter + outputs
box(13.2, 4.6, 2.5, 1.3, "3. REPORTER\nLLM writes summary,\nfindings, gaps", BLUE, 9.5, True)
arrow((12.3, 5.25), (13.2, 5.25), "step notes", tpos=(12.75, 5.35), size=8)
box(13.2, 2.9, 2.5, 1.2, "Final structured result\nreport.json + report.md\n+ trace.json", GREEN, 9.2, True)
arrow((14.45, 4.6), (14.45, 4.1))
box(13.2, 0.95, 2.5, 1.45, "Run facts come from real\nrecords, not the LLM:\nfailures, recoveries, tools,\ntokens. Source URLs are\nchecked against what\nthe agent actually saw", GREY, 7.8)
arrow((14.45, 2.4), (14.45, 2.9))

# dashed LLM connections
arrow((4.4, 8.15), (4.4, 5.9), ls=":", color="#7a4fc0")
arrow((9.2, 8.15), (9.2, 7.1), ls=":", color="#7a4fc0")
arrow((14.45, 8.15), (14.45, 5.9), ls=":", color="#7a4fc0")

# trace bar
box(0.3, 0.15, 15.4, 0.55, "TRACE LOGGER: every plan step, thought, tool call, error and recovery is printed live and saved to JSON",
    GREY, 9.5, True)

fig.savefig(OUT, dpi=150, bbox_inches="tight", facecolor="white")
print("wrote", OUT)
