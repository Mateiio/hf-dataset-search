"""Figures and PDF for reports/paper_hs_search.md.

    python -m edisearch.measure.paper            figures -> reports/figures/, PDF -> reports/paper_hs_search.pdf

Reads data/portal_compare.json (from `python -m edisearch.measure.portal`), the
lexical-weight ranks of edisearch.measure.weight (built on first use; needs Ollama)
and the rewrite ranks of edisearch.measure.rewrite. The agent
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

from hf_search.settings import FOUND_TOP  # noqa: E402
from edisearch.paths import REPORTS, ROOT  # noqa: E402

DATA = ROOT / "data"
FIG = REPORTS / "figures"
PAPER = REPORTS / "paper_hs_search.md"

# reference palette, light mode (categorical slots 1-3), validated
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, INK2, GRID = "#1f1f1f", "#6b6b6b", "#e7e7e7"

NAMES = {"hybrid": "hybrid-tf-idf", "hybrid-bm25": "hybrid-bm25"}  # engine mode -> name in the paper

GROUPS = [  # (label, test), in the column order of the paper's Table 2
    ("Held-out,\nparaphrased (40)", lambda r: r["source"] == "ai heldout different words"),
    ("Held-out,\nmetadata terms (40)", lambda r: r["source"] == "ai heldout own words"),
    ("Search tuning,\nparaphrased (40)", lambda r: r["source"] == "ai different words"),
    ("Search tuning,\nmetadata terms (40)", lambda r: r["source"] == "ai own words"),
    ("Curated set\n(26)", lambda r: not r["source"].startswith("ai ")),
]
SERIES = [("edi_portal", "EDI's search", BLUE), ("semantic", "semantic", ORANGE),
          ("hybrid-bm25", "hybrid-bm25", AQUA)]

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
    return sum(1 for r in rows if (r["ranks"].get(name) or 999) <= FOUND_TOP)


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
    out = FIG / "fig2-found-in-top5.png"
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    return out


def weights() -> dict:
    """{"set|mode|weight": {"own_words": found, "different_words": found}} for the
    generated sets, from edisearch.measure.weight (cached ranks; needs Ollama once)."""
    from edisearch.measure import weight
    out = {}
    for r in weight.table(weight.ranks()):
        if r["set"] == "people":
            continue
        for w in weight.WEIGHTS:
            out.setdefault(f"{r['set']}|{r['engine']}|{w}", {})[r["kind"]] = r[f"found at {w}"]
    return out


def fig_weights(wt) -> Path:
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.2), dpi=200, sharey=True)
    for ax, (which, title) in zip(axes, [("first", "Search tuning set"),
                                         ("heldout", "Held-out set (written afterwards)")]):
        _style(ax)
        vals = {m: [wt[f"{which}|{m}|{w}"]["different_words"] for w in (1.0, 0.5)]
                for m in ("hybrid", "hybrid-bm25")}
        for mode, color, style in (("hybrid", BLUE, "-"), ("hybrid-bm25", ORANGE, (0, (3, 2)))):
            ys = vals[mode]
            ax.plot([0, 1], ys, color=color, linewidth=2, linestyle=style, marker="o",
                    markersize=7, markeredgecolor="white", markeredgewidth=1.5, label=NAMES[mode])
        for x, ha, dx in ((0, "right", -0.06), (1, "left", 0.06)):
            a, b = vals["hybrid"][x], vals["hybrid-bm25"][x]
            if a == b:
                ax.text(x + dx, a, f"{a}  both" if x else str(a), ha=ha, va="center", fontsize=8, color=INK)
            else:
                for m, v in vals.items():
                    ax.text(x + dx, v[x], f"{v[x]}  {NAMES[m]}" if x else str(v[x]), ha=ha, va="center",
                            fontsize=8, color=INK)
        ax.yaxis.set_major_locator(matplotlib.ticker.MultipleLocator(5))
        ax.set_xticks([0, 1], ["w = 1.0", "w = 0.5"], fontsize=8, color=INK)
        ax.set_xlim(-0.4, 1.9)
        ax.set_title(title, fontsize=9, color=INK)
    axes[0].set_ylabel("Paraphrased questions: targets in top 5 (of 40)", fontsize=8, color=INK2)
    axes[0].set_ylim(0, 20)
    axes[0].legend(frameon=False, fontsize=8, loc="lower right")
    out = FIG / "fig3-fusion-weight.png"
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
    out = FIG / "fig5-agent.png"
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    return out


FLOW_TOOLS = [  # (tool, what it does, the data it reaches, what that is)
    ("search_datasets", "ranks datasets for a query", "Search index",
     "hybrid-tf-idf, w = 1.0,\nover 458 Harvard Forest datasets"),
    ("describe_dataset", "title, years, methods,\ncolumns with units", "Dataset records",
     "EML metadata of the\ndata snapshot"),
    ("load_table", "downloads one table, shows\nits rows and a summary", "Harvard Forest Data Archive",
     "data tables, cached\nafter the first download"),
    ("run_python", "runs a script the model writes", "Sandbox",
     "no network; reads downloaded\ntables, writes in the run folder;\nat most 300 s per script"),
    ("trend_over_years", "writes a trend script\n(OLS, Theil-Sen, Mann-Kendall)", None, None),
    ("final_answer", "answer, datasets, figures,\ncaveats in fixed fields", "Answer",
     "refused if a dataset id\nor figure is invalid"),
]


def fig_agent_flow() -> Path:
    """Figure 1, the analysis agent's loop: the model, its six tools (numbered as in the
    paper's Section 2.7), the data each tool reaches, and what is saved. Drawn from FLOW_TOOLS; the limits are those of hf_analyst.config."""
    from matplotlib.patches import FancyBboxPatch
    from hf_analyst.config import MAX_STEPS, SCRIPT_TIMEOUT_S
    fig, ax = plt.subplots(figsize=(9.6, 6.5), dpi=200)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 106)
    ax.axis("off")
    tint = {"model": "#e3eefb", "tool": "#f3f3f3", "res": "#ffffff", "out": "#fde9de"}

    def box(x, y, w, h, title, sub="", kind="tool", mono=False):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.2",
                                    facecolor=tint[kind], edgecolor=INK2, linewidth=0.8))
        cy = y + h / 2
        if sub:
            ax.text(x + w / 2, cy + 1.6, title, ha="center", va="bottom", fontsize=7.6, color=INK,
                    weight="bold", family="monospace" if mono else None)
            ax.text(x + w / 2, cy - 0.2, sub, ha="center", va="top", fontsize=6.3, color=INK2,
                    linespacing=1.15)
        else:
            ax.text(x + w / 2, cy, title, ha="center", va="center", fontsize=7.6, color=INK,
                    weight="bold", family="monospace" if mono else None)

    def arrow(x0, y0, x1, y1, both=False, dashed=False, color=INK2):
        ax.annotate("", xy=(x1, y1), xytext=(x0, y0),
                    arrowprops=dict(arrowstyle="<|-|>" if both else "-|>", color=color, lw=0.9,
                                    linestyle=(0, (3, 2)) if dashed else "-", shrinkA=0, shrinkB=0,
                                    mutation_scale=7))

    # question -> model
    box(1, 53, 14, 14, "Question", "in plain language", "res")
    box(22, 24, 17, 74, "Language model",
        f"Claude Opus 5.5\nor gpt-oss:20b\n\ncalls one tool a turn\nand reads its result;\n"
        f"at most {MAX_STEPS} model turns", "model")
    arrow(15, 60, 22, 60)
    # tools and what they reach
    n = len(FLOW_TOOLS)
    top, step, th = 100, 13.2, 11.5
    ys = [top - i * step - th for i in range(n)]
    for k, ((name, does, res, what), y) in enumerate(zip(FLOW_TOOLS, ys), 1):
        box(46, y, 24, th, f"{k}  {name}", does, "tool", mono=True)
        arrow(39, y + th / 2, 46, y + th / 2, both=True)
        if res:
            kind = "out" if name == "final_answer" else "res"
            h = th if name != "run_python" else th + step
            yy = y if name != "run_python" else y - step
            box(74.5, yy, 25, h, res, what, kind)
            arrow(70, y + th / 2, 74.5, y + th / 2)
    y_trend = ys[4]
    y_call = ys[0] + th / 2 + 1.2
    arrow(70, y_trend + th / 2, 74.5, y_trend + th / 2)
    ax.text(72.2, y_trend + th / 2 + 0.8, "script", fontsize=5.8, color=INK2, ha="center", va="bottom")
    for x, head in ((30.5, "Loop and language model"), (58, "Tools"), (87, "Data")):
        ax.text(x, 103.5, head, ha="center", va="center", fontsize=8.6, color=INK, style="italic")
    ax.text(42.5, y_call, "call / result", fontsize=6.2, color=INK2, ha="center", va="bottom")
    # saved run and what reads it
    y0, h0 = 0, 12
    box(22, y0, 20, h0, "Run folder", "every model turn,\nscript and output", "out")
    box(50, y0, 20, h0, "Quality measures", "computed by code\nfrom the saved runs", "out")
    box(78, y0, 21, h0, "Review page", "answers with their\nevidence, for a person", "out")
    arrow(30.5, 24, 30.5, y0 + h0, dashed=True)
    arrow(42, y0 + h0 / 2, 50, y0 + h0 / 2)
    arrow(70, y0 + h0 / 2, 78, y0 + h0 / 2)
    ax.text(32, 18, "saved", fontsize=6.2, color=INK2, va="center")
    out = FIG / "fig1-agent-flow.png"
    fig.savefig(out, bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)
    return out


REWRITE_SETS = [("heldout", "different_words", "Held-out set,\nparaphrased (40)"),   # the primary test first
                ("first", "different_words", "Search tuning set,\nparaphrased (40)"),
                ("people", "people", "Curated set\n(26)")]
REWRITE_SERIES = [("none|alone", "No rewriting", BLUE),
                  ("claude-haiku-5-5|appended", "Haiku rewrite, appended", ORANGE),
                  ("claude-sonnet-5-5|appended", "Sonnet rewrite, appended", AQUA)]


def fig_rewrite() -> Path | None:
    """Targets in the top 5 with hybrid-bm25, from edisearch.measure.rewrite."""
    from edisearch.measure import rewrite
    groups = []
    for which, kind, label in REWRITE_SETS:
        its = rewrite.items(which)
        rw = rewrite.rewrites(which, [t for t, _, _ in its])
        ranks = rewrite.search_ranks(which, its, rw)
        texts = [t for t, _, k in its if k == kind]
        groups.append((label, ranks, texts))
    if not groups:
        return None
    fig, ax = plt.subplots(figsize=(7.6, 3.6), dpi=200)
    _style(ax)
    w = 0.26
    for i, (key, label, color) in enumerate(REWRITE_SERIES):
        xs, ys, ns = [], [], []
        for g, (_, ranks, texts) in enumerate(groups):
            n = sum(1 for t in texts if (ranks.get((*key.split("|"), "hybrid-bm25", t)) or 999) <= FOUND_TOP)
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
    out = FIG / "fig4-rewrite.png"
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
table { border-collapse: collapse; margin: 6pt 0 10pt; font-size: 8.6pt; width: 100%; }
tr { break-inside: avoid; }
th, td { border-bottom: 1px solid #ddd; padding: 2.5pt 4pt; vertical-align: top; text-align: left; }
th { border-bottom: 1.5px solid #888; }
img { max-width: 86%; display: block; margin: 8pt auto 2pt; }
p.caption { font-size: 9pt; color: #444; text-align: left; margin-top: 0; }
code { font-size: 9pt; }
.back { font-size: 8.6pt; line-height: 1.25; }
.back li { text-align: left; }
.back h2 { font-size: 11pt; margin: 10pt 0 3pt; }
.back h2.appendix { break-before: page; margin-top: 0; }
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
    # Acknowledgements and references in smaller type, as in most papers.
    if "<h2>Acknowledgements</h2>" in html:
        html = html.replace("<h2>Acknowledgements</h2>",
                            '<div class="back"><h2>Acknowledgements</h2>') + "</div>"
    # Each appendix starts on a new page.
    html = html.replace("<h2>Appendix", '<h2 class="appendix">Appendix')
    page = REPORTS / "paper_hs_search.html"
    page.write_text(f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{CSS}</style>"
                    f"</head><body>{html}</body></html>", encoding="utf-8")
    edge = shutil.which("msedge") or next(
        (p for p in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                     r"C:\Program Files\Microsoft\Edge\Application\msedge.exe") if Path(p).exists()),
        None)
    if not edge:
        raise SystemExit("Microsoft Edge not found; open reports/paper_hs_search.html and print to PDF")
    out = REPORTS / "paper_hs_search.pdf"
    subprocess.run([edge, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={out}", page.resolve().as_uri()], check=True,
                   capture_output=True, timeout=120)
    return out


def main() -> int:
    FIG.mkdir(parents=True, exist_ok=True)
    res = json.loads((DATA / "portal_compare.json").read_text(encoding="utf-8"))
    for f in (fig_portal(res), fig_weights(weights()), fig_agent_flow(), fig_agent(), fig_rewrite(), pdf()):
        if f:
            print(f.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
