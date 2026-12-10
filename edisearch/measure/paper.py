"""Figures and PDF for reports/paper.md.

    python -m edisearch.measure.paper            figures -> reports/figures/, PDF -> reports/paper.pdf

Reads data/portal_compare.json (from `python -m edisearch.measure.portal`) and
runs/tier3/paper_weights.json, which it builds on first use (both hybrids at
word weight 1.0 and 0.5 on both AI-written sets; needs Ollama). The agent
figure uses the counts in AGENT, from the agent's quality pages
(`python -m hf_analyst.quality examples`, 8 December 2026). The paper's figure
lines (`![Figure N...](figures/...)`) are kept as written; the PDF is the
Markdown rendered to HTML and printed by Microsoft Edge in headless mode.
Generated files are not committed.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker  # noqa: E402

from edisearch.paths import REPORTS, ROOT  # noqa: E402

DATA = ROOT / "data"
FIG = REPORTS / "figures"
WEIGHTS = ROOT / "runs" / "tier3" / "paper_weights.json"
PAPER = REPORTS / "paper.md"

# reference palette, light mode (categorical slots 1-3), validated
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, INK2, GRID = "#1f1f1f", "#6b6b6b", "#e7e7e7"

GROUPS = [  # (label, test)
    ("People\n(26)", lambda r: not r["source"].startswith("ai ")),
    ("First set,\nown words (40)", lambda r: r["source"] == "ai own words"),
    ("First set,\ndifferent words (40)", lambda r: r["source"] == "ai different words"),
    ("Held-out,\nown words (40)", lambda r: r["source"] == "ai heldout own words"),
    ("Held-out,\ndifferent words (40)", lambda r: r["source"] == "ai heldout different words"),
]
SERIES = [("edi_portal", "EDI portal", BLUE), ("semantic", "semantic (ours)", ORANGE),
          ("hybrid-bm25", "hybrid-bm25 (ours)", AQUA)]

# Claude Opus 5.5, 5 December batch, 5 runs per question; gpt-oss:20b, 6 runs per question
AGENT = {
    "questions": ["1. Soil temperature", "2. Canopy nitrogen", "3. Canopy openings"],
    "Opus: finished (of 5)": [5, 5, 5],
    "Opus: used the core dataset (of 5)": [5, 5, 2],
    "Opus: same main result as most runs (of 5)": [4, 5, 3],
    "gpt-oss:20b: finished (of 6)": [2, 4, 1],
}


def _style(ax):
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(INK2)
    ax.tick_params(colors=INK2, length=0)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def found(rows, name):
    return sum(1 for r in rows if (r["ranks"].get(name) or 999) <= 5)


def fig_portal(res) -> Path:
    rows = res["rows"]
    groups = [(g, test) for g, test in GROUPS if any(test(r) for r in rows)]
    fig, ax = plt.subplots(figsize=(8.6, 3.9), dpi=200)
    _style(ax)
    w = 0.26
    for i, (key, label, color) in enumerate(SERIES):
        xs, ys = [], []
        for g, (_, test) in enumerate(groups):
            grp = [r for r in rows if test(r)]
            if grp:
                xs.append(g + (i - 1) * (w + 0.02))
                ys.append(100 * found(grp, key) / len(grp))
        bars = ax.bar(xs, ys, width=w, color=color, label=label, edgecolor="white", linewidth=1)
        for b, y in zip(bars, ys):
            ax.text(b.get_x() + b.get_width() / 2, y + 1.5, f"{y:.0f}", ha="center",
                    va="bottom", fontsize=7.5, color=INK)
    ax.set_xticks(range(len(groups)), [g for g, _ in groups], fontsize=8, color=INK)
    ax.set_ylim(0, 108)
    ax.set_ylabel("Target in top 5 (% of questions)", fontsize=8.5, color=INK2)
    ax.legend(frameon=False, fontsize=8, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.12))
    out = FIG / "fig1-found-in-top5.png"
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    return out


def weights() -> dict:
    if WEIGHTS.exists():
        return json.loads(WEIGHTS.read_text(encoding="utf-8"))
    from edisearch.index import store
    from edisearch.measure import portal, testset
    records = store.load_records()
    out = {}
    for which in ("first", "heldout"):
        qs = testset.load_questions(which)
        for mode in ("hybrid", "hybrid-bm25"):
            for w in (1.0, 0.5):
                eng = store.get_engine(mode, records, lex_weight=w)
                n = {"own_words": 0, "different_words": 0}
                for q in qs:
                    for kind in n:
                        ranked = [portal.series(h.dataset) for h in eng.search(q[kind], k=5)]
                        n[kind] += q["dataset"] in ranked
                out[f"{which}|{mode}|{w}"] = n
                print(which, mode, w, n, flush=True)
    WEIGHTS.parent.mkdir(parents=True, exist_ok=True)
    WEIGHTS.write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out


def fig_weights(wt) -> Path:
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.2), dpi=200, sharey=True)
    for ax, (which, title) in zip(axes, [("first", "First set (weight tuned here)"),
                                         ("heldout", "Held-out set (written afterwards)")]):
        _style(ax)
        vals = {m: [wt[f"{which}|{m}|{w}"]["different_words"] for w in (1.0, 0.5)]
                for m in ("hybrid", "hybrid-bm25")}
        for mode, color, style in (("hybrid", BLUE, "-"), ("hybrid-bm25", ORANGE, (0, (3, 2)))):
            ys = vals[mode]
            ax.plot([0, 1], ys, color=color, linewidth=2, linestyle=style, marker="o",
                    markersize=7, markeredgecolor="white", markeredgewidth=1.5, label=mode)
        for x, ha, dx in ((0, "right", -0.06), (1, "left", 0.06)):
            a, b = vals["hybrid"][x], vals["hybrid-bm25"][x]
            if a == b:
                ax.text(x + dx, a, f"{a}  both" if x else str(a), ha=ha, va="center", fontsize=8, color=INK)
            else:
                for m, v in vals.items():
                    ax.text(x + dx, v[x], f"{v[x]}  {m}" if x else str(v[x]), ha=ha, va="center",
                            fontsize=8, color=INK)
        ax.yaxis.set_major_locator(matplotlib.ticker.MultipleLocator(5))
        ax.set_xticks([0, 1], ["weight 1.0", "weight 0.5"], fontsize=8, color=INK)
        ax.set_xlim(-0.4, 1.9)
        ax.set_title(title, fontsize=9, color=INK)
    axes[0].set_ylabel("Different-words targets in top 5 (of 40)", fontsize=8, color=INK2)
    axes[0].set_ylim(0, 20)
    axes[0].legend(frameon=False, fontsize=8, loc="lower right")
    out = FIG / "fig2-fusion-weight.png"
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    return out


def fig_agent() -> Path:
    keys = [k for k in AGENT if k != "questions"]
    colors = [BLUE, ORANGE, AQUA, "#6a4ce2"]
    fig, ax = plt.subplots(figsize=(8.2, 3.4), dpi=200)
    _style(ax)
    w = 0.19
    for i, (k, c) in enumerate(zip(keys, colors)):
        denom = 6 if "of 6" in k else 5
        xs = [q + (i - 1.5) * (w + 0.02) for q in range(3)]
        ys = [100 * v / denom for v in AGENT[k]]
        bars = ax.bar(xs, ys, width=w, color=c, label=k, edgecolor="white", linewidth=1)
        for b, v in zip(bars, AGENT[k]):
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.5, f"{v}/{denom}",
                    ha="center", va="bottom", fontsize=7, color=INK)
    ax.set_xticks(range(3), AGENT["questions"], fontsize=8.5, color=INK)
    ax.set_ylim(0, 112)
    ax.set_ylabel("% of runs", fontsize=8.5, color=INK2)
    ax.legend(frameon=False, fontsize=7.5, ncol=2, loc="upper center", bbox_to_anchor=(0.5, 1.22))
    out = FIG / "fig4-agent.png"
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    return out


REWRITE_SETS = [("first", "different_words", "First set,\ndifferent words (40)"),
                ("heldout", "different_words", "Held-out set,\ndifferent words (40)"),
                ("people", "people", "People's\nquestions (26)")]
REWRITE_SERIES = [("none|alone", "No rewriting", BLUE),
                  ("claude-haiku-5-5|appended", "Haiku rewrite, appended", ORANGE),
                  ("claude-sonnet-5-5|appended", "Sonnet rewrite, appended", AQUA)]


def fig_rewrite() -> Path | None:
    """Targets in the top 5 with hybrid-bm25, from `python -m edisearch.measure.rewrite`."""
    from edisearch.measure import portal, testset
    groups = []
    for which, kind, label in REWRITE_SETS:
        path = ROOT / "runs" / "tier3" / f"rewrite-ranks-{which}.json"
        if not path.exists():
            continue
        ranks = json.loads(path.read_text(encoding="utf-8"))
        if which == "people":
            texts = [q["query"] for q in portal.queries() if not q["source"].startswith("ai ")]
        else:
            texts = [q[kind] for q in testset.load_questions(which)]
        groups.append((label, ranks, texts))
    if not groups:
        return None
    fig, ax = plt.subplots(figsize=(7.6, 3.6), dpi=200)
    _style(ax)
    w = 0.26
    for i, (key, label, color) in enumerate(REWRITE_SERIES):
        xs, ys, ns = [], [], []
        for g, (_, ranks, texts) in enumerate(groups):
            n = sum(1 for t in texts if (ranks.get(f"{key}|hybrid-bm25|{t}") or 999) <= 5)
            xs.append(g + (i - 1) * (w + 0.02))
            ys.append(100 * n / len(texts))
            ns.append(f"{n}/{len(texts)}")
        bars = ax.bar(xs, ys, width=w, color=color, label=label, edgecolor="white", linewidth=1)
        for b, y, lab in zip(bars, ys, ns):
            ax.text(b.get_x() + b.get_width() / 2, y + 1.5, lab, ha="center", va="bottom",
                    fontsize=7.5, color=INK)
    ax.set_xticks(range(len(groups)), [g[0] for g in groups], fontsize=8, color=INK)
    ax.set_ylim(0, 80)
    ax.set_ylabel("Target in top 5, hybrid-bm25 (%)", fontsize=8.5, color=INK2)
    ax.legend(frameon=False, fontsize=8, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.13))
    out = FIG / "fig3-rewrite.png"
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    return out


CSS = """
@page { size: Letter; margin: 0.75in 0.8in; }
body { font-family: Georgia, 'Times New Roman', serif; font-size: 10pt; line-height: 1.33; color: #1f1f1f; }
h1 { font-size: 16pt; line-height: 1.25; margin: 0 0 6pt; }
h2 { font-size: 12.5pt; margin: 16pt 0 4pt; }
h3 { font-size: 11pt; margin: 12pt 0 3pt; }
p, li { text-align: justify; }
table { border-collapse: collapse; margin: 6pt 0 10pt; font-size: 8.6pt; width: 100%; page-break-inside: avoid; }
th, td { border-bottom: 1px solid #ddd; padding: 2.5pt 4pt; vertical-align: top; text-align: left; }
th { border-bottom: 1.5px solid #888; }
img { max-width: 86%; display: block; margin: 8pt auto 2pt; }
p.caption { font-size: 9pt; color: #444; text-align: left; margin-top: 0; }
code { font-size: 9pt; }
"""


def pdf() -> Path:
    import markdown
    lines, prev = [], ""
    for line in PAPER.read_text(encoding="utf-8").splitlines():
        is_item = re.match(r"\s*(-|\d+\.) ", line)
        if is_item and prev.strip() and not re.match(r"\s*(-|\d+\.) ", prev):
            lines.append("")          # Python-Markdown needs a blank line before a list
        lines.append(line)
        prev = line
    html = markdown.markdown("\n".join(lines), extensions=["tables"])
    html = html.replace("<p><em>Figure", '<p class="caption"><em>Figure')
    page = REPORTS / "paper.html"
    page.write_text(f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{CSS}</style>"
                    f"</head><body>{html}</body></html>", encoding="utf-8")
    edge = shutil.which("msedge") or next(
        (p for p in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                     r"C:\Program Files\Microsoft\Edge\Application\msedge.exe") if Path(p).exists()),
        None)
    if not edge:
        raise SystemExit("Microsoft Edge not found; open reports/paper.html and print to PDF")
    out = REPORTS / "paper.pdf"
    subprocess.run([edge, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={out}", page.resolve().as_uri()], check=True,
                   capture_output=True, timeout=120)
    return out


def main() -> int:
    FIG.mkdir(parents=True, exist_ok=True)
    res = json.loads((DATA / "portal_compare.json").read_text(encoding="utf-8"))
    for f in (fig_portal(res), fig_weights(weights()), fig_agent(), fig_rewrite(), pdf()):
        if f:
            print(f.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
