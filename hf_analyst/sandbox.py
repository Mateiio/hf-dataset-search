"""Run a model-written Python script, one step at a time, and keep it.

Each script is saved in the run folder as step-NN.py with two names already
defined at the top, DATA (the downloaded tables) and OUT (the run folder), so
it can be re-run by hand later and gives the same output. It runs in a separate
Python process, inside the run folder, with a time limit.

`check()` refuses scripts that start other programs, open network connections
or delete files. The script then runs under guard.py, which refuses reading or
listing anything outside the run folder and the downloaded tables (so a script
cannot see other runs, the repository or .env) and writing outside the run
folder. Together they catch accidents and a curious model, not a determined
attacker: this is not a security sandbox. Use `--confirm` to read and approve
each script before it runs.
"""

from __future__ import annotations

import ast
import os
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

from hf_analyst.config import CACHE, SCRIPT_TIMEOUT_S

GUARD = Path(__file__).resolve().parent / "guard.py"
# matplotlib's font cache, kept outside the run folder and the repository
MPL_CONFIG = Path(tempfile.gettempdir()) / "answer-matplotlib"

BANNED_MODULES = {
    "subprocess", "socket", "requests", "urllib", "urllib3", "http", "httpx",
    "aiohttp", "shutil", "ctypes", "multiprocessing", "ftplib", "smtplib",
    "telnetlib", "webbrowser", "paramiko", "pty",
}
# Attribute calls refused whatever object they are called on.
BANNED_METHODS = {
    "system", "popen", "unlink", "rmdir", "removedirs", "rmtree", "kill",
    "killpg", "startfile", "chmod", "chown", "fork", "execv", "execve",
    "execvp", "spawnv", "spawnl",
}
# Refused only when called on the os module (os.remove), since `list.remove`
# and `str.replace` are everyday analysis code.
BANNED_OS_FUNCTIONS = {"remove", "rename", "replace", "truncate"}
BANNED_BUILTINS = {"exec", "eval", "compile", "__import__", "breakpoint", "input"}

HEADER = '''\
# Step {step} of an answer-agent run, written by {model}.
# Question: {question}
# Re-run on its own with:  python {script}
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / {data_rel!r}).resolve())
# ---- written by the model from here on ----
'''
MODEL_CODE_MARK = HEADER.rstrip("\n").splitlines()[-1]   # where the model's code starts


def check(code: str) -> list[str]:
    """Reasons to refuse the script, or an empty list."""
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return [f"syntax error on line {e.lineno}: {e.msg}"]
    problems = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            mods = [node.module or ""]
        else:
            mods = []
        for m in mods:
            if m.split(".")[0] in BANNED_MODULES:
                problems.append(f"imports {m}")
        if isinstance(node, ast.Call):
            f = node.func
            if isinstance(f, ast.Name) and f.id in BANNED_BUILTINS:
                problems.append(f"calls {f.id}()")
            if isinstance(f, ast.Attribute):
                if f.attr in BANNED_METHODS:
                    problems.append(f"calls .{f.attr}()")
                if (f.attr in BANNED_OS_FUNCTIONS and isinstance(f.value, ast.Name)
                        and f.value.id == "os"):
                    problems.append(f"calls os.{f.attr}()")
    return sorted(set(problems))


@dataclass
class Result:
    step: int
    script: Path
    returncode: int | None          # None when stopped by the time limit
    stdout: str
    stderr: str
    seconds: float
    new_files: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.returncode == 0


def _listing(folder: Path) -> dict[str, float]:
    """Every file under the run folder, by its path relative to the folder.
    Subfolders count: a model that writes "OUT/fig.png" as a string makes a
    folder named OUT inside the run folder."""
    return {p.relative_to(folder).as_posix(): p.stat().st_mtime
            for p in folder.rglob("*") if p.is_file() and "__pycache__" not in p.parts}


def _env(tmp: str) -> dict:
    """The script's environment. TMP, TEMP and TMPDIR point to its own empty
    temp folder, the only temp space guard.py lets it use."""
    env = dict(os.environ)
    env.update({"MPLBACKEND": "Agg", "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1",
                "MPLCONFIGDIR": str(MPL_CONFIG), "TMP": tmp, "TEMP": tmp, "TMPDIR": tmp})
    return env


def _data_rel(run_dir: Path) -> str:
    try:
        return Path(os.path.relpath(CACHE, run_dir)).as_posix()
    except ValueError:               # Windows: cache and run on different drives
        return CACHE.resolve().as_posix()


def write_script(code: str, run_dir: Path, step: int, model: str, question: str) -> Path:
    script = run_dir / f"step-{step:02d}.py"
    header = HEADER.format(
        step=step, model=model,
        question=" ".join(question.split())[:200],
        script=script.name,
        data_rel=_data_rel(run_dir))
    script.write_text(header + code.rstrip() + "\n", encoding="utf-8")
    return script


def execute(script: Path, timeout: int = SCRIPT_TIMEOUT_S, save: bool = True) -> Result:
    """Run a saved script in its own folder and, with `save`, keep what it
    printed next to it as step-NN.out.txt."""
    run_dir = script.parent
    step = int(script.stem.split("-")[1])
    before = _listing(run_dir)
    t0 = time.perf_counter()
    tmp = tempfile.TemporaryDirectory(prefix="answer-script-", ignore_cleanup_errors=True)
    try:
        p = subprocess.run([sys.executable, str(GUARD), str(CACHE), script.name],
                           cwd=run_dir, env=_env(tmp.name),
                           stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
        code, out, err = p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired as e:
        def text(b):
            return b.decode("utf-8", "replace") if isinstance(b, bytes) else (b or "")
        code, out = None, text(e.stdout)
        err = text(e.stderr) + f"\nStopped after {timeout} s (time limit)."
    finally:
        tmp.cleanup()
    seconds = time.perf_counter() - t0
    after = _listing(run_dir)
    own = {script.name, script.with_suffix(".out.txt").name}
    new = sorted(n for n, m in after.items()
                 if n not in own and (n not in before or m > before[n]))
    if save:
        script.with_suffix(".out.txt").write_text(saved_text(out, err), encoding="utf-8")
    return Result(step, script, code, out, err, seconds, new)


def saved_text(out: str, err: str) -> str:
    """What step-NN.out.txt holds: the printed output, then any errors."""
    return out + ("\n--- errors ---\n" + err if err.strip() else "")


def run(code: str, run_dir: Path, step: int, model: str, question: str,
        timeout: int = SCRIPT_TIMEOUT_S) -> Result:
    return execute(write_script(code, run_dir, step, model, question), timeout)
