"""A page in your browser for the answer agent.

    python -m hf_analyst.web                  ->  opens http://127.0.0.1:8765
    python -m hf_analyst.web --port 9000 --no-browser

Type a question, pick Claude or a free model on this computer, and watch the
run as it happens: each search, the tables it downloads, every script with
what it printed, and the chart as soon as it is drawn. The answer, chart,
datasets, caveats and code show when it finishes. Every earlier run in runs/
is listed and opens instantly, with no model and no cost, and its steps can
be replayed.

It is the same agent as `python -m hf_analyst`, with the same run folders, so
runs started here and on the command line sit side by side. The page is
web/answer.html. The server is stdlib http.server, like the search page's,
and listens on this computer only (127.0.0.1). Questions can be asked only
from the page it serves: each launch makes a new token, and requests from
other sites or host names are refused. One question runs at a time.

    GET  /                          the page
    GET  /api/status                models, search engine, the running question
    GET  /api/runs                  every run folder, newest first
    GET  /api/runs/<run>            one run: summary, steps, scripts, datasets
    GET  /runs/<run>/<file>         a figure, script or output file from a run
    POST /api/ask                   {"question", "model", "effort", "max_steps"}
    GET  /api/jobs/<job>/events     the running question's steps (server-sent events)
    POST /api/jobs/<job>/stop       stop after the current step
"""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import sys
import threading
import time
import traceback
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from hf_analyst import config, fetch, local, sandbox
from hf_search import ollama
from hf_search.paths import WEB

PAGE = WEB / "answer.html"
TOKEN_SLOT = b"__ANSWER_TOKEN__"
PORT = 8765
EFFORTS = ["low", "medium", "high", "xhigh", "max"]
MAX_QUESTION_CHARS = 1000
MAX_NOTE_CHARS = 1500           # a model's notes in one turn, as the page shows them
MAX_BODY_BYTES = 64_000
KEEPALIVE_S = 15

# Files of a run the page may fetch, by extension.
FILE_TYPES = {
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
    ".gif": "image/gif", ".py": "text/plain; charset=utf-8",
    ".txt": "text/plain; charset=utf-8", ".md": "text/plain; charset=utf-8",
    ".json": "application/json; charset=utf-8", ".jsonl": "text/plain; charset=utf-8",
    ".csv": "text/plain; charset=utf-8",
}
# The line in each saved script after which the model's own code starts.
MODEL_CODE_MARK = sandbox.HEADER.rstrip("\n").splitlines()[-1]

_RUN_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
_STAMP = re.compile(r"(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})(\d{2})-")
_ENGINE = re.compile(r"^Search engine: (.*?)\. Top \d+ for ")
_HIT = re.compile(r"^\d+\. (hf\d+): (.*) \(([^;()]*); (\d+) tables?, (\d+) columns?\)\."
                  r"(?: Matched: (.*?)\.?)?$")
_YEARS = re.compile(r"^Years: (.*?)(?:\. Place: .*)?$")
_LOADED = re.compile(r"^Loaded (.+) from (hf\d+) \(([\d.]+) MB, ([\d,]+) rows?, "
                     r"([\d,]+) columns?\)\.")


def model_name(model: str) -> str:
    """How the page names a model: "Claude Opus 5.5", "gpt-oss:20b"."""
    if local.is_local(model):
        return local.local_name(model).removesuffix(":latest")
    parts = model.split("-")
    if len(parts) >= 3 and parts[0] == "claude":
        version = ".".join(p for p in parts[2:] if p.isdigit())
        return f"Claude {parts[1].title()} {version}".strip()
    return model


def _clip(text: str, n: int) -> str:
    text = (text or "").strip()
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def _args(value) -> dict:
    """Tool arguments as a dict; local models sometimes send JSON text."""
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return {}
        return value if isinstance(value, dict) else {}
    return {}


def call_label(name: str, inp) -> str:
    """What a tool call is doing, in a few words, for the page."""
    a = _args(inp)
    if name == "search_datasets":
        return f"Searching the archive for “{_clip(str(a.get('query', '')), 80)}”"
    if name == "describe_dataset":
        table = a.get("table")
        return f"Reading about {a.get('dataset_id', 'a dataset')}" + (
            f", table {table}" if table else "")
    if name == "load_table":
        return f"Downloading {a.get('filename', 'a table')}"
    if name == "run_python":
        return "Running a script"
    if name == "trend_over_years":
        return f"Fitting a trend to {a.get('value_column', 'a column')} over the years"
    if name == "final_answer":
        return "Writing up the answer"
    return f"Asking for a tool named {name}"


class Steps:
    """Turns transcript entries into the short events the page draws.

    Used live (one entry at a time, as a run writes them) and to read back a
    finished run's transcript.jsonl, so both look the same on the page."""

    def __init__(self):
        self.turns = 0

    def add(self, e: dict) -> list[dict]:
        kind, t = e.get("kind"), e.get("t", 0)
        if kind == "start":
            return [{"type": "start", "t": t, "question": e.get("question", ""),
                     "model": e.get("model", ""), "name": model_name(e.get("model", "")),
                     "effort": e.get("effort", ""), "max_steps": e.get("max_steps"),
                     "search_engine": e.get("search_engine", ""),
                     "run_dir": e.get("run_dir")}]
        if kind == "model":
            self.turns += 1
            notes, calls = [], []
            for b in e.get("content") or []:
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "thinking" and (b.get("summary") or "").strip():
                    notes.append(_clip(b["summary"], MAX_NOTE_CHARS))
                elif b.get("type") == "text" and (b.get("text") or "").strip():
                    notes.append(_clip(local.clean(b["text"]), MAX_NOTE_CHARS))
                elif b.get("type") == "tool_use":
                    calls.append({"tool": b.get("name"),
                                  "label": call_label(b.get("name") or "", b.get("input"))})
            return [{"type": "turn", "t": t, "n": self.turns,
                     "notes": [n for n in notes if n], "calls": calls,
                     "cut_off": e.get("stop_reason") == "max_tokens"}]
        if kind == "tool":
            return [self.tool(e)]
        if kind == "reminder":
            return [{"type": "reminder", "t": t}]
        if kind == "warning":
            return [{"type": "warning", "t": t, "text": e.get("text", "")}]
        if kind == "error":
            return [{"type": "error", "t": t, "text": e.get("error", "")}]
        if kind == "end":
            return [{"type": "end", "t": t, "stop": e.get("stop", ""),
                     "cost": e.get("est_cost_usd"), "usage": e.get("usage") or {}}]
        return []

    @staticmethod
    def tool(e: dict) -> dict:
        name, t = e.get("name", ""), e.get("t", 0)
        a = _args(e.get("input"))
        result = e.get("result") if isinstance(e.get("result"), str) else ""
        error = e.get("error")
        if name == "search_datasets":
            lines = result.splitlines()
            m = _ENGINE.match(lines[0]) if lines else None
            hits = []
            for line in lines[1:]:
                h = _HIT.match(line)
                if h:
                    hits.append({"id": h[1], "title": h[2], "years": h[3],
                                 "tables": int(h[4]), "columns": int(h[5]),
                                 "why": h[6] or ""})
            return {"type": "search", "t": t, "query": a.get("query", ""),
                    "engine": m[1] if m else "", "hits": hits}
        if name == "describe_dataset":
            ev = {"type": "describe", "t": t, "id": a.get("dataset_id", ""),
                  "table": a.get("table")}
            if error:
                return {**ev, "error": error}
            lines = result.splitlines()
            if lines and ": " in lines[0]:
                ev["title"] = lines[0].split(": ", 1)[1]
            y = _YEARS.match(lines[1]) if len(lines) > 1 else None
            ev["years"] = y[1] if y else ""
            return ev
        if name == "load_table":
            ev = {"type": "load", "t": t, "id": a.get("dataset_id", ""),
                  "file": a.get("filename", "")}
            if error:
                return {**ev, "error": error}
            m = _LOADED.match(result)
            if m:
                ev.update(mb=float(m[3]), rows=int(m[4].replace(",", "")),
                          columns=int(m[5].replace(",", "")))
            return ev
        if name in ("run_python", "trend_over_years"):
            status = e.get("status") or ""
            ev = {"type": "script", "t": t, "step": e.get("step"), "status": status,
                  "ok": status == "ok", "seconds": e.get("seconds"),
                  "files": e.get("new_files") or []}
            ev["figures"] = [f for f in ev["files"] if f.lower().endswith(".png")]
            if e.get("refused"):
                ev["refused"] = e["refused"]
            if e.get("declined"):
                ev["declined"] = True
            if error:
                ev["error"] = error
            return ev
        if name == "final_answer":
            return {"type": "final", "t": t, "ok": not error, "error": error or ""}
        return {"type": "unknown_tool", "t": t, "name": name, "error": error or ""}


def read_steps(run_dir: Path) -> list[dict]:
    """The page's events for a run folder's transcript.jsonl."""
    path = Path(run_dir) / "transcript.jsonl"
    if not path.exists():
        return []
    steps, out = Steps(), []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict):
            if entry.get("kind") == "start":
                # The folder may have been renamed or moved since the run
                # (examples/ holds copies); its files are under its name now.
                entry = {**entry, "run_dir": Path(run_dir).name}
            out += steps.add(entry)
    return out


def _read_json(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _asked_from_name(name: str) -> str:
    m = _STAMP.match(name)
    return f"{m[1]}-{m[2]}-{m[3]} {m[4]}:{m[5]}" if m else ""


def _start_entry(run_dir: Path) -> dict:
    try:
        with open(run_dir / "transcript.jsonl", encoding="utf-8") as f:
            first = json.loads(f.readline() or "{}")
    except (OSError, ValueError):
        return {}
    return first if isinstance(first, dict) and first.get("kind") == "start" else {}


def run_item(run_dir: Path, running: bool = False) -> dict:
    """One row of the runs list."""
    s = _read_json(run_dir / "run.json")
    if s:
        found, missing = s.get("numbers_found") or [], s.get("numbers_not_found") or []
        figures = s.get("figures") or []
        return {"id": run_dir.name, "finished": True, "running": False,
                "question": s.get("question", ""), "model": s.get("model", ""),
                "name": model_name(s.get("model", "")), "asked": s.get("asked", ""),
                "stop": s.get("stop", ""), "can_answer": s.get("can_answer", ""),
                "seconds": s.get("seconds"), "cost": s.get("est_cost_usd"),
                "scripts": len(s.get("scripts") or []),
                "figure": figures[0] if figures else None,
                "numbers": [len(found), len(found) + len(missing)]}
    start = _start_entry(run_dir)
    try:
        question = (run_dir / "question.txt").read_text(encoding="utf-8").strip()
    except OSError:
        question = start.get("question", "")
    model = start.get("model", "")
    return {"id": run_dir.name, "finished": False, "running": running,
            "question": question, "model": model, "name": model_name(model),
            "asked": _asked_from_name(run_dir.name), "stop": "", "can_answer": "",
            "seconds": None, "cost": None, "scripts": len(list(run_dir.glob("step-*.py"))),
            "figure": None, "numbers": [0, 0]}


def list_runs(runs_dir: Path, running: str | None = None) -> list[dict]:
    """Every run folder, newest first."""
    runs_dir = Path(runs_dir)
    if not runs_dir.is_dir():
        return []
    dirs = [d for d in runs_dir.iterdir()
            if d.is_dir() and _RUN_NAME.fullmatch(d.name)
            and ((d / "question.txt").exists() or (d / "run.json").exists())]
    return [run_item(d, running=d.name == running)
            for d in sorted(dirs, key=lambda d: d.name, reverse=True)]


def dataset_info(ids) -> dict:
    """Title, years and page of each dataset id."""
    recs = fetch.records()
    out = {}
    for ds in ids:
        rec = recs.get(ds)
        if rec is None:
            continue
        b, e = rec.temporal.get("begin", ""), rec.temporal.get("end", "")
        out[ds] = {"title": rec.title, "years": f"{b} to {e}" if b and e and b != e else b or e,
                   "url": fetch.page_url(ds)}
    return out


def _script(path: Path, info: dict) -> dict:
    text = path.read_text(encoding="utf-8", errors="replace")
    code = text.split(MODEL_CODE_MARK, 1)[1].lstrip("\n") if MODEL_CODE_MARK in text else text
    out_path = path.with_suffix(".out.txt")
    saved = out_path.read_text(encoding="utf-8", errors="replace") if out_path.exists() else ""
    printed, _, errors = saved.partition("\n--- errors ---\n")
    m = re.search(r"(\d+)", path.stem)
    return {"file": path.name, "step": int(m[1]) if m else None, "code": code.rstrip(),
            "output": printed.rstrip(), "errors": errors.rstrip(),
            "ok": info.get("ok"), "seconds": info.get("seconds")}


def run_details(run_dir: Path, running: bool = False) -> dict:
    """Everything the page shows for one run."""
    run_dir = Path(run_dir)
    s = _read_json(run_dir / "run.json")
    item = run_item(run_dir, running)
    steps = read_steps(run_dir)
    by_file = {x.get("file"): x for x in (s or {}).get("scripts") or []}
    for ev in steps:                       # a run still going has no run.json yet
        if ev["type"] == "script" and ev.get("step"):
            by_file.setdefault(f"step-{ev['step']:02d}.py",
                               {"ok": ev["ok"], "seconds": ev.get("seconds")})
    scripts = [_script(p, by_file.get(p.name, {}))
               for p in sorted(run_dir.glob("step-*.py"))]
    ids = list((s or {}).get("datasets") or [])
    for t in (s or {}).get("tables") or []:
        if t.get("dataset") not in ids:
            ids.append(t.get("dataset"))
    return {"id": run_dir.name, "path": str(run_dir.resolve()), "item": item,
            "summary": s, "steps": steps, "scripts": scripts,
            "datasets": dataset_info(ids)}


# ---------------------------------------------------------------- running a question

class Job:
    """One question being answered, in its own thread, with the events the
    page has been sent so far (kept, so a page that reloads sees them all)."""

    def __init__(self, question: str, model: str, effort: str, max_steps: int):
        self.id = secrets.token_hex(8)
        self.question, self.model = question, model
        self.effort, self.max_steps = effort, max_steps
        self.started = time.time()
        self.events: list[dict] = []
        self.cond = threading.Condition()
        self.done = False
        self.stop_requested = False
        self.run = None
        self.run_dir: str | None = None
        self.steps = Steps()

    def info(self) -> dict:
        return {"id": self.id, "question": self.question, "model": self.model,
                "name": model_name(self.model), "effort": self.effort,
                "max_steps": self.max_steps, "run_dir": self.run_dir,
                "elapsed": round(time.time() - self.started, 1), "done": self.done,
                "stop_requested": self.stop_requested}

    def push(self, *events: dict) -> None:
        with self.cond:
            self.events.extend(events)
            self.cond.notify_all()

    def finish(self) -> None:
        with self.cond:
            self.done = True
            self.cond.notify_all()

    def listener(self, run, entry: dict) -> None:
        """Called by the run for each transcript entry (see agent.ask)."""
        self.run = run
        if self.stop_requested:
            run.stop_requested = True
        events = self.steps.add(entry)
        for ev in events:
            if ev["type"] == "start":
                self.run_dir = run.dir.name
                ev["run_dir"] = run.dir.name
            elif ev["type"] == "turn":
                ev["cost"] = run.cost()
                ev["max_steps"] = run.max_steps
        if events:
            self.push(*events)

    def stop(self) -> None:
        self.stop_requested = True
        if self.run is not None:
            self.run.stop_requested = True


class App:
    """What the server knows: the runs folder, the token, the questions asked."""

    def __init__(self, runs_dir: Path = config.RUNS, token: str | None = None,
                 port: int = PORT):
        from hf_analyst import agent
        from hf_analyst.tools import Search
        self.runs_dir = Path(runs_dir)
        self.token = token or secrets.token_urlsafe(24)
        self.port = port
        self.jobs: dict[str, Job] = {}
        self.current: Job | None = None
        self.lock = threading.Lock()
        self.preparing = False
        self._search = None
        # Swapped for fakes in the tests.
        self.ask = agent.ask
        self.claude_client = agent.claude_client
        self.setup_error = agent.SetupError
        self.make_search = Search

    @property
    def hosts(self) -> set[str]:
        return {f"127.0.0.1:{self.port}", f"localhost:{self.port}"}

    @property
    def origins(self) -> set[str]:
        return {f"http://{h}" for h in self.hosts}

    def active(self) -> Job | None:
        job = self.current
        return job if job is not None and not job.done else None

    def search(self):
        """The search engine, built once and rebuilt when search by meaning
        becomes possible (Ollama started after this server did)."""
        with self.lock:
            s = self._search
            if s is None or (s.hybrid is None and ollama.available() and ollama.has_model()):
                self._search = s = self.make_search()
            return s

    def status(self) -> dict:
        names = local.tool_models()
        claude = [m for m in [config.MODEL, *config.PRICES] if not local.is_local(m)]
        claude = list(dict.fromkeys(claude))
        meaning = names is not None and ollama.has_model()
        job = self.active()
        return {
            "datasets": len(fetch.records()),
            "search": "meaning and keywords" if meaning else "keywords only",
            "default_model": config.MODEL,
            "effort": config.EFFORT, "efforts": EFFORTS, "max_steps": config.MAX_STEPS,
            "claude": {"key": bool(os.environ.get("ANTHROPIC_API_KEY")),
                       "models": [{"id": m, "name": model_name(m)} for m in claude]},
            "local": {"running": names is not None,
                      "models": [{"id": local.PREFIX + n, "name": n} for n in names or []]},
            "active": job.info() if job else None,
            "runs_dir": str(self.runs_dir.resolve()),
        }

    def run_dir(self, name: str) -> Path | None:
        """A run folder by name, only if it is directly inside the runs folder."""
        if not _RUN_NAME.fullmatch(name or ""):
            return None
        root = self.runs_dir.resolve()
        d = (root / name).resolve()
        return d if d.parent == root and d.is_dir() else None

    def start(self, body: dict) -> tuple[int, dict]:
        """Check a question and its model, then answer it in a new thread."""
        question = " ".join(str(body.get("question") or "").split())
        model = str(body.get("model") or config.MODEL).strip()
        effort = str(body.get("effort") or config.EFFORT)
        try:
            max_steps = int(body.get("max_steps") or config.MAX_STEPS)
        except (TypeError, ValueError):
            max_steps = config.MAX_STEPS
        if not question:
            return 400, {"error": "Type a question first."}
        if len(question) > MAX_QUESTION_CHARS:
            return 400, {"error": f"Keep the question under {MAX_QUESTION_CHARS} characters."}
        if effort not in EFFORTS:
            return 400, {"error": f"Effort must be one of {', '.join(EFFORTS)}."}
        max_steps = max(3, min(max_steps, 60))
        with self.lock:
            busy = self.active()
            if busy or self.preparing:
                return 409, {"error": "A question is already running. Wait for it to "
                                      "finish, or stop it.",
                             "job": busy.id if busy else None}
            self.preparing = True
        try:
            client = None
            if local.is_local(model):
                why = local.problem(model)
                if why:
                    return 400, {"error": why}
            else:
                try:
                    client = self.claude_client(model)
                except self.setup_error as e:
                    return 400, {"error": str(e)}
            job = Job(question, model, effort, max_steps)
            with self.lock:
                self.jobs[job.id] = job
                self.current = job
            threading.Thread(target=self._work, args=(job, client), daemon=True,
                             name=f"answer-{job.id}").start()
            return 200, {"job": job.id, "info": job.info()}
        finally:
            with self.lock:
                self.preparing = False

    def _work(self, job: Job, client) -> None:
        try:
            search = self.search()
            if job.stop_requested:
                job.push({"type": "end", "t": 0, "stop": config.STOPPED, "cost": 0,
                          "usage": {}})
                job.push({"type": "done", "run_dir": None, "summary": None})
                return
            run = self.ask(job.question, model=job.model, effort=job.effort,
                           max_steps=job.max_steps, runs_dir=self.runs_dir,
                           client=client, search=search, listener=job.listener)
            job.push({"type": "done", "run_dir": run.dir.name,
                      "summary": _read_json(run.dir / "run.json")})
        except Exception as e:                          # noqa: BLE001
            traceback.print_exc()
            job.push({"type": "error", "t": None,
                      "text": f"The run failed: {type(e).__name__}: {e}"})
            job.push({"type": "done", "run_dir": job.run_dir, "summary": None})
        finally:
            job.finish()

    def stop(self, job_id: str) -> tuple[int, dict]:
        job = self.jobs.get(job_id)
        if job is None:
            return 404, {"error": "No such question."}
        if not job.done:
            job.stop()
        return 200, {"job": job.id, "stopping": not job.done}


# ---------------------------------------------------------------- HTTP

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "AnswerAgent/1"
    timeout = 300                       # an idle connection is closed after this

    @property
    def app(self) -> App:
        return self.server.app

    def log_message(self, fmt, *args):               # the run's own lines are enough
        pass

    def _send(self, code: int, body: bytes, ctype: str, headers: dict | None = None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        if self.close_connection:
            self.send_header("Connection", "close")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if body:
            self.wfile.write(body)

    def _json(self, code: int, obj) -> None:
        body = json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8")
        self._send(code, body, "application/json; charset=utf-8")

    def _host_ok(self) -> bool:
        # Refusing other host names stops a web page elsewhere from reaching
        # this server through DNS rebinding.
        return self.headers.get("Host", "") in self.app.hosts

    def do_GET(self):                                    # noqa: N802
        if not self._host_ok():
            return self._json(403, {"error": "Open this page at http://127.0.0.1."})
        path = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
        try:
            if path in ("/", "/index.html"):
                return self._page()
            if path == "/favicon.ico":
                return self._send(204, b"", "text/plain")
            if path == "/api/status":
                return self._json(200, self.app.status())
            if path == "/api/runs":
                job = self.app.active()
                return self._json(200, {"runs": list_runs(
                    self.app.runs_dir, running=job.run_dir if job else None)})
            m = re.fullmatch(r"/api/runs/([^/]+)", path)
            if m:
                d = self.app.run_dir(m[1])
                if d is None:
                    return self._json(404, {"error": "No such run."})
                job = self.app.active()
                return self._json(200, run_details(d, running=bool(job and
                                                                   job.run_dir == d.name)))
            m = re.fullmatch(r"/api/jobs/([0-9a-f]+)/events", path)
            if m:
                return self._events(m[1])
            m = re.fullmatch(r"/runs/([^/]+)/(.+)", path)
            if m:
                return self._file(m[1], m[2])
        except (BrokenPipeError, ConnectionError):
            return
        return self._json(404, {"error": "Not found."})

    def do_POST(self):                                   # noqa: N802
        # A refused request's body is never read, so the connection can't be
        # reused for another request. Questions are few; always close it.
        self.close_connection = True
        origin = self.headers.get("Origin")
        if not self._host_ok() or (origin is not None and origin not in self.app.origins):
            return self._json(403, {"error": "Questions can be asked only from this page."})
        if not secrets.compare_digest(self.headers.get("X-Answer-Token", ""),
                                      self.app.token):
            return self._json(403, {"error": "This page is out of date. Reload it."})
        if not self.headers.get("Content-Type", "").startswith("application/json"):
            return self._json(415, {"error": "Send JSON."})
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = -1
        if not 0 <= n <= MAX_BODY_BYTES:
            return self._json(413, {"error": "Too long."})
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self._json(400, {"error": "Not JSON."})
        if not isinstance(body, dict):
            return self._json(400, {"error": "Send a JSON object."})
        path = urllib.parse.urlsplit(self.path).path
        if path == "/api/ask":
            return self._json(*self.app.start(body))
        m = re.fullmatch(r"/api/jobs/([0-9a-f]+)/stop", path)
        if m:
            return self._json(*self.app.stop(m[1]))
        return self._json(404, {"error": "Not found."})

    def _page(self) -> None:
        if not PAGE.exists():
            return self._json(500, {"error": f"Missing {PAGE}"})
        # Only the page's own script may run, so text a model wrote can never
        # become code even if it slipped past the escaping.
        nonce = secrets.token_urlsafe(16)
        body = (PAGE.read_bytes().replace(TOKEN_SLOT, self.app.token.encode())
                .replace(b"<script>", f'<script nonce="{nonce}">'.encode(), 1))
        self._send(200, body, "text/html; charset=utf-8", {
            "Content-Security-Policy": (
                "default-src 'self'; img-src 'self' data:; style-src 'self' "
                f"'unsafe-inline'; script-src 'nonce-{nonce}'; connect-src 'self'; "
                "frame-ancestors 'none'; base-uri 'none'; form-action 'none'"),
            "X-Frame-Options": "DENY"})

    def _file(self, run_name: str, rel: str) -> None:
        d = self.app.run_dir(run_name)
        parts = rel.split("/")
        if d is None or any(p in ("", ".", "..") for p in parts):
            return self._json(404, {"error": "No such file."})
        p = (d / rel).resolve()
        ctype = FILE_TYPES.get(p.suffix.lower())
        if ctype is None or not p.is_relative_to(d) or not p.is_file():
            return self._json(404, {"error": "No such file."})
        self._send(200, p.read_bytes(), ctype)

    def _events(self, job_id: str) -> None:
        """The job's events as server-sent events, from where the page left off."""
        job = self.app.jobs.get(job_id)
        if job is None:
            return self._json(404, {"error": "No such question."})
        last = self.headers.get("Last-Event-ID", "")
        i = int(last) + 1 if last.isdigit() else 0
        with job.cond:
            if job.done and i >= len(job.events):
                return self._send(204, b"", "text/plain")    # nothing more: don't reconnect
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        hello = {"type": "hello", "job": job.info()}
        self.wfile.write(f"data: {json.dumps(hello, ensure_ascii=False)}\n\n".encode())
        self.wfile.flush()
        while True:
            with job.cond:
                if i >= len(job.events) and not job.done:
                    job.cond.wait(timeout=KEEPALIVE_S)
                batch, done = job.events[i:], job.done
            chunks = []
            for ev in batch:
                chunks.append(f"id: {i}\ndata: {json.dumps(ev, ensure_ascii=False, default=str)}\n\n")
                i += 1
            self.wfile.write(("".join(chunks) or ": still working\n\n").encode("utf-8"))
            self.wfile.flush()
            if done:
                return


class Server(ThreadingHTTPServer):
    daemon_threads = True
    # On Windows, SO_REUSEADDR would let two servers share a port silently.
    allow_reuse_address = os.name != "nt"


def make_server(app: App, port: int = PORT, tries: int = 20) -> Server:
    """A server on the first free port from `port` up; sets app.port."""
    last = None
    for p in range(port, port + tries):
        try:
            srv = Server(("127.0.0.1", p), Handler)
        except OSError as e:
            last = e
            continue
        app.port = srv.server_address[1]
        srv.app = app
        return srv
    raise SystemExit(f"No free port from {port} to {port + tries - 1} ({last}). "
                     "Pass --port with another number.")


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="python -m hf_analyst.web", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=PORT, help=f"first port to try (default {PORT})")
    ap.add_argument("--runs-dir", default=str(config.RUNS))
    ap.add_argument("--no-browser", action="store_true", help="don't open the page")
    args = ap.parse_args(argv)

    app = App(Path(args.runs_dir))
    srv = make_server(app, args.port)
    url = f"http://127.0.0.1:{app.port}/"
    print("Answer agent page:", url, "(Ctrl+C to stop)")
    names = local.tool_models()
    print("  Claude:", "ANTHROPIC_API_KEY found" if os.environ.get("ANTHROPIC_API_KEY")
          else "no ANTHROPIC_API_KEY in this window (free models still work)")
    print("  Free models:", ", ".join(names) if names else
          "none found" if names is not None else
          f"Ollama isn't running. {local.WSL_HINT}")
    print("  Runs folder:", app.runs_dir.resolve())
    if not args.no_browser:
        threading.Timer(0.6, webbrowser.open, args=(url,)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
