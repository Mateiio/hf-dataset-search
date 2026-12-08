"""Settings for the answer agent. Each one can be overridden by an environment
variable, and the model, effort and step limit also by command-line flags."""

from __future__ import annotations

import os
import subprocess
from functools import lru_cache
from pathlib import Path

from hf_search.paths import DATA, ROOT

# Downloaded data tables, shared by every run. Not committed (see .gitignore).
CACHE = DATA / "answer-cache"

# One folder per question: scripts, printed output, figures, answer.md.
RUNS = Path(os.environ.get("ANSWER_RUNS", ROOT / "runs"))

MODEL = os.environ.get("ANSWER_MODEL", "claude-opus-5-5")
EFFORT = os.environ.get("ANSWER_EFFORT", "high")        # low | medium | high | xhigh | max
MAX_STEPS = int(os.environ.get("ANSWER_MAX_STEPS", "25"))  # model turns per question
MAX_TOKENS = 16000                                      # per model turn

# How a run can end. run.stop holds one of these (the step limit one is
# filled in with the number of turns); the page and the tests compare to them.
ANSWERED = "answered"
NO_FINAL_ANSWER = "the model stopped without calling final_answer"
STEP_LIMIT = "step limit reached ({} model turns)"
STOPPED = "stopped by the user"             # the Stop button on python -m hf_analyst.web

# A model-written script is stopped after this long.
SCRIPT_TIMEOUT_S = int(os.environ.get("ANSWER_SCRIPT_TIMEOUT", "300"))

# Refuse to download a single table larger than this.
MAX_DOWNLOAD_MB = float(os.environ.get("ANSWER_MAX_MB", "300"))

# US dollars per million tokens: input, output, cache write, cache read.
# List prices as of November 2026, used only for the cost estimate in each
# run's report. Check current pricing before quoting a cost anywhere.
PRICES = {
    "claude-opus-5-5": (4.00, 20.00, 5.00, 0.20),
    "claude-sonnet-5-5": (2.00, 10.00, 2.50, 0.10),
    "claude-haiku-5-5": (0.10, 0.50, 0.125, 0.01),
}


@lru_cache(maxsize=1)
def code_version() -> str:
    """The git commit the agent runs from, with "+changes" if files were edited
    since, so every run records which code made it. Empty if git is missing."""
    try:
        head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                              capture_output=True, text=True, timeout=10).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"],
                               cwd=ROOT, capture_output=True, text=True,
                               timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""
    return head + ("+changes" if head and dirty else "")


def environment() -> dict:
    """Python, the operating system and the versions of the packages the agent and its
    scripts use, so every run records what it ran on."""
    import platform
    from importlib import metadata
    out = {"python": platform.python_version(), "os": platform.platform(terse=True)}
    for pkg in ("anthropic", "numpy", "pandas", "scipy", "matplotlib", "statsmodels", "scikit-learn"):
        try:
            out[pkg] = metadata.version(pkg)
        except metadata.PackageNotFoundError:
            out[pkg] = None
    return out
