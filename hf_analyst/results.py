"""A results page and scorecard for the answer agent's test questions.

    python -m hf_analyst.results runs                        every run in runs/
    python -m hf_analyst.results runs --batch batch-20261205-170202
    python -m hf_analyst.results examples --out reports/results.html
    python -m hf_analyst.results examples --reader          a short page for a researcher: answers first

Reads each run folder's run.json and chart. Any question works: the ones listed in
examples/test-questions.json come first, with their short labels, then any other
question found in the runs. Groups runs by question, model and batch, and measures only what the runs did: did it finish, did it analyze the
dataset both AI judges rated core (examples/ai-judge-grades.json, where a
question has grades), did repeats pick
the same data, were the answer's numbers printed by a script, time and cost.
Whether an answer is right is left to people who know the data.
"""
import argparse, base64, html, re, statistics, sys

from hf_analyst import metrics
from hf_analyst.metrics import load_runs, load_grades, short_label, test_questions  # noqa: F401
from collections import Counter
from pathlib import Path

GRADE_WORD = {3: "core", 2: "useful", 1: "marginal", 0: "not relevant"}


def esc(x):
    return html.escape(str(x), quote=True)


def first_sentences(text, n=2):
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return " ".join(parts[:n])


loaded = metrics.datasets_analyzed
stop_word = metrics.how_it_ended


def summarize(group, grades):
    """The numbers the page shows for one group of repeats; every metric comes from hf_analyst.metrics."""
    m = metrics.summarize(group, grades)
    return dict(
        n=m["runs"], fin=m["finished"], used_core=m["used core dataset"],
        cores=sorted(metrics.core_datasets(group[0]["question"], grades)),
        found=m["numbers found"], total=m["numbers in answer"], agree=m["same data each run"],
        ds=Counter(d for r in group for d in metrics.datasets_analyzed(r)),
        sec=m["median seconds"], cost=m["median cost $"],
        search=Counter(r.get("search_engine", "?").split(" (")[0].split(":")[0] for r in group),
        stops=Counter(metrics.how_it_ended(r) for r in group),
    )


def bar(frac, label):
    pct = 0 if frac is None else round(100 * frac)
    return (f'<div class="meter"><span style="width:{pct}%"></span></div>'
            f'<span class="mv">{esc(label)}</span>')


def img_tag(path, alt):
    data = base64.b64encode(path.read_bytes()).decode()
    return f'<img src="data:image/png;base64,{data}" alt="{esc(alt)}">'


def group_label(r):
    m = r.get("model", "?")
    m = "Claude Opus 5.5" if "opus" in m else ("gpt-oss:20b (free, on the laptop)" if "gpt-oss" in m else m)
    b = r["_batch"]
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    when = "Dec 3 (first version)" if b == "dec3-v1" else f"{months[int(b[10:12]) - 1]} {int(b[12:14])}, {int(b[15:17]) % 12 or 12}:{b[17:19]} {'PM' if int(b[15:17]) >= 12 else 'AM'}"
    return m, when


def scorecard(runs, grades=None):
    """One row per question, model and batch (see hf_analyst.metrics.scorecard)."""
    return metrics.scorecard(runs, grades).to_dict("records")


def show_question(runs, q, model="opus"):
    """In a notebook: the first repeat run's answer and chart for question number q (its _q, from 0),
    then one line per repeat run of the same model (any model if it has none)."""
    import pandas as pd
    from IPython.display import Image, Markdown, display
    mine = [r for r in runs if r["_q"] == q and r["_batch"] != "dec3-v1"]
    group = [r for r in mine if model in (r.get("model") or "")] or mine
    group.sort(key=lambda r: (r["_batch"], r.get("repeat") or 0))
    if not group:
        print("No repeat runs of this question are saved yet.")
        return
    first = group[0]
    display(Markdown(f"**Answer from run {first.get('repeat')}, as the agent wrote it:**\n\n> " + (first.get("answer") or "")))
    for f in first.get("figures") or []:
        if (first["_dir"] / f).exists():
            display(Image(filename=str(first["_dir"] / f), width=720))
            break
    table = pd.DataFrame([{
        "run": r.get("repeat"),
        "data analyzed": ", ".join(sorted(loaded(r))),
        "can the data answer it?": r.get("can_answer") or "not recorded",
        "first sentence of the answer": first_sentences(r.get("answer") or "", 1),
    } for r in group]).set_index("run")
    display(table.style.set_properties(**{"text-align": "left"}))


def build(runs, out, batches=(), grades=None):
    grades = load_grades() if grades is None else grades
    if batches:
        runs = [r for r in runs if r["_batch"] in batches]
    groups = {}
    for r in runs:
        groups.setdefault((r["_batch"], r.get("model")), []).append(r)
    # main group: the largest Claude batch that is not the Dec 3 one
    claude = [k for k in groups if "opus" in (k[1] or "") and k[0] != "dec3-v1"]
    main = max(claude, key=lambda k: (len(groups[k]), k[0])) if claude else max(groups, key=lambda k: len(groups[k]))
    order = [main] + sorted(k for k in groups if k != main)

    # headline figures over the main group
    G = groups[main]
    qtext = {r["_q"]: r["question"] for r in runs}
    qidx = sorted(qtext)
    per_q = {i: [r for r in G if r["_q"] == i] for i in qidx}
    S = {i: summarize(g, grades) if g else None for i, g in per_q.items()}
    n_all = len(G)
    fin_all = sum(s["fin"] for s in S.values() if s)
    graded = [s for s in S.values() if s and s["used_core"] is not None]
    core_all = sum(s["used_core"] for s in graded)
    core_n = sum(s["n"] for s in graded)
    f_all = sum(s["found"] for s in S.values() if s)
    t_all = sum(s["total"] for s in S.values() if s)
    n_q = sum(1 for g in per_q.values() if g)
    per = Counter(len(g) for g in per_q.values() if g).most_common(1)[0][0]
    model, when = group_label(G[0])

    kpis = [
        (f"{fin_all} of {n_all}", "runs finished with a full answer"),
        (f"{core_all} of {core_n}", "runs used the dataset both AI judges rated core"),
        (f"{f_all} of {t_all}", "numbers in answers traced to a script's printed output"),
        (f"${statistics.median([r.get('est_cost_usd') or 0 for r in G]):.2f}", "median cost of one answer"),
    ]

    # scorecard rows: every group, every question
    rows = []
    for k in order:
        g = groups[k]
        m, w = group_label(g[0])
        for i in qidx:
            gi = [r for r in g if r["_q"] == i]
            if not gi:
                continue
            s = summarize(gi, grades)
            core_cell = ('<span class="mv">not graded</span>' if s["used_core"] is None
                         else bar(s["used_core"] / s["n"], f"{s['used_core']} of {s['n']}"))
            rows.append(f"""<tr class="{'main' if k == main else ''}">
<td>{esc(short_label(qtext[i]))}</td><td>{esc(m)}<br><small>{esc(w)}, {esc(" and ".join(s['search']))} search</small></td>
<td class="n">{s['n']}</td>
<td>{bar(s['fin'] / s['n'], f"{s['fin']} of {s['n']}")}{'' if s['fin'] == s['n'] else '<br><small>' + esc(", ".join(f"{k} {v}" for k, v in s['stops'].items() if k != "answered")) + '</small>'}</td>
<td>{core_cell}</td>
<td>{bar(s['agree'], '-' if s['agree'] is None else f"{s['agree']:.2f}")}</td>
<td>{bar(s['found'] / s['total'] if s['total'] else None, f"{s['found']} of {s['total']}")}</td>
<td class="n">{s['sec']:.0f} s</td><td class="n">${s['cost']:.2f}</td></tr>""")

    # one section per question
    secs = []
    for num, i in enumerate((i for i in qidx if per_q[i]), 1):
        g = per_q[i]
        if not g:
            continue
        s = S[i]
        g = sorted(g, key=lambda r: r.get("repeat") or 0)
        feat = next((r for r in g if r.get("stop") == "answered" and r.get("figures")), g[0])
        fig = ""
        for f in feat.get("figures") or []:
            p = feat["_dir"] / f
            if p.exists():
                fig = img_tag(p, f"Chart from run {feat.get('repeat')}")
                break
        ds_rows = []
        for d, c in sorted(s["ds"].items(), key=lambda x: (-x[1], x[0])):
            a, b = grades[qtext[i]].get(d, (None, None))
            gw = "not graded" if a is None and b is None else f"{GRADE_WORD.get(a, '-')} / {GRADE_WORD.get(b, '-')}"
            ds_rows.append(f'<tr><td><a href="https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id={esc(d.upper())}">{esc(d)}</a></td>'
                           f'<td class="n">{c} of {s["n"]}</td><td>{esc(gw)}</td></tr>')
        missed = [d for d in s["cores"] if d not in s["ds"]]
        core_note = ("No AI judge grades for this question yet." if not s["cores"]
                     else "Core datasets no run used: " + ", ".join(missed) + "." if missed
                     else "Every core dataset was used by at least one run.")
        run_rows = "".join(
            f"""<details><summary>Run {esc(r.get('repeat') or '?')}: {esc(', '.join(r.get('datasets') or []) or 'no datasets recorded')},
can the data answer it: {esc(r.get('can_answer') or 'not recorded')}, {len(r.get('numbers_found') or [])} of {len(r.get('numbers_found') or []) + len(r.get('numbers_not_found') or [])} numbers traced, {r.get('seconds') or 0:.0f} s, ${r.get('est_cost_usd') or 0:.2f}</summary>
<p>{esc(r.get('answer') or '')}</p></details>""" for r in g)
        caveats = feat.get("caveats") or []
        if isinstance(caveats, str):
            caveats = [caveats]
        cav = "".join(f"<li>{esc(c)}</li>" for c in caveats)
        secs.append(f"""<section class="band q" id="q{num}">
<div class="wrap">
<h2>{num}. {esc(qtext[i])}</h2>
<div class="qgrid">
<div>
<h3>The answer (run {esc(feat.get('repeat'))} of {s['n']}, shown as written)</h3>
<p class="ans">{esc(feat.get('answer') or '')}</p>
{f'<h3>Caveats the agent listed</h3><ol class="cav">{cav}</ol>' if cav else ''}
</div>
<figure>{fig}<figcaption>Chart made by the agent's own script in run {esc(feat.get('repeat'))}.</figcaption></figure>
</div>
<div class="two">
<div>
<h3>Data the runs analyzed</h3>
<div class="scroll"><table><thead><tr><th>Dataset</th><th class="n">Runs</th><th>AI judges' grade (A / B)</th></tr></thead><tbody>{''.join(ds_rows)}</tbody></table></div>
<p class="note">{esc(core_note)}</p>
</div>
<div>
<h3>All {s['n']} runs</h3>
{run_rows}
</div>
</div>
</div></section>""")

    engines = ", ".join(f"{k} ({v} of {len(G)} runs)" for k, v in Counter(r.get("search_engine", "?").split(" (")[0] for r in G).items())
    page = TEMPLATE.format(
        model=esc(model), when=esc(when), n=n_all, per=per, n_q=n_q, engines=esc(engines),
        kpis="".join(f'<div class="kpi"><b>{esc(a)}</b><span>{esc(b)}</span></div>' for a, b in kpis),
        rows="".join(rows), sections="".join(secs),
        code=esc(G[0].get("code_version", "?")),
    )
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(page, encoding="utf-8")
    return main, {k: len(v) for k, v in groups.items()}


def dataset_titles():
    """hfNNN -> title, from the search engine's records (empty if unavailable)."""
    try:
        from hf_search import corpus
        return {r.id: r.title for r in corpus.load()}
    except Exception:
        return {}


def steady_sentence(group):
    """One plain sentence on whether repeats used the same data."""
    n = len(group)
    sets = [frozenset(d.upper() for d in loaded(r)) for r in group]
    counts = Counter(d for st in sets for d in st)
    join = lambda xs: " and ".join([", ".join(xs[:-1]), xs[-1]] if len(xs) > 1 else xs)
    if len(set(sets)) == 1:
        return f"All {n} answers used the same data: {join(sorted(sets[0])) or 'none'}."
    always = sorted(d for d, c in counts.items() if c == n)
    rest = "; ".join(f"{d} in {c} of {n}" for d, c in sorted(counts.items(), key=lambda x: (-x[1], x[0])) if c < n)
    if always:
        return f"All {n} answers used {join(always)}. Other data used: {rest}."
    return f"The {n} answers did not all use the same data: {rest}."


def build_reader(runs, out, batch=None):
    """A short page for a researcher: answers first, how steady the repeats were,
    and what we would like to ask them. One batch (the largest Claude batch by default)."""
    claude = Counter(r["_batch"] for r in runs if "opus" in (r.get("model") or "") and r["_batch"] != "dec3-v1")
    batch = batch or (claude.most_common(1)[0][0] if claude else runs[0]["_batch"])
    G = [r for r in runs if r["_batch"] == batch]
    titles = dataset_titles()
    qtext = {r["_q"]: r["question"] for r in G}
    per = Counter(Counter(r["_q"] for r in G).values()).most_common(1)[0][0]
    secs = []
    for num, q in enumerate(sorted(qtext), 1):
        g = sorted((r for r in G if r["_q"] == q), key=lambda r: r.get("repeat") or 0)
        feat = next((r for r in g if r.get("stop") == "answered" and r.get("figures")), g[0])
        fig = ""
        for f in feat.get("figures") or []:
            if (feat["_dir"] / f).exists():
                fig = img_tag(feat["_dir"] / f, "Chart from the first answer")
                break
        counts = Counter(d for r in g for d in loaded(r))
        data = "".join(
            f'<li><a href="https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id={esc(d.upper())}">'
            f'{esc(d.upper())}</a> {esc(titles.get(d, ""))} <small>(used in {c} of {len(g)} answers)</small></li>'
            for d, c in sorted(counts.items(), key=lambda x: (-x[1], x[0])))
        caveats = feat.get("caveats") or []
        if isinstance(caveats, str):
            caveats = [caveats]
        cav = "".join(f"<li>{esc(c)}</li>" for c in caveats)
        others = "".join(f"<li><b>Answer {esc(r.get('repeat'))}:</b> {esc(first_sentences(r.get('answer') or '', 2))}</li>"
                         for r in g if r is not feat)
        secs.append(f"""<section class="band q" id="q{num}"><div class="wrap">
<h2>{num}. {esc(qtext[q])}</h2>
<div class="qgrid"><div>
<p class="ans">{esc(feat.get('answer') or '')}</p>
{f'<h3>Limits the tool noted</h3><ol class="cav">{cav}</ol>' if cav else ''}
</div><figure>{fig}<figcaption>The tool drew this chart with its own analysis code.</figcaption></figure></div>
<div class="two"><div>
<h3>Data it used</h3><ul class="data">{data}</ul>
<p class="note">{esc(steady_sentence(g))}</p>
</div><div>
<h3>How the other {len(g) - 1} answers began</h3>
<ul class="others">{others}</ul>
</div></div>
</div></section>""")
    style = TEMPLATE[TEMPLATE.index("<style>"):TEMPLATE.index("</style>") + 8]
    page = READER_TEMPLATE.format(
        style=style + "<style>.data,.others{{padding-left:20px}}.data li,.others li{{margin:6px 0}}.ask ol{{margin:8px 0 0;padding-left:22px}}.ask li{{margin:6px 0}}</style>",
        n_q=len(qtext), per=per, sections="".join(secs)).replace("{{", "{").replace("}}", "}")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(page, encoding="utf-8")
    return batch


READER_TEMPLATE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Answers from the Harvard Forest archive</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Archivo:wght@500;700&family=Source+Sans+3:wght@400;600&display=swap" rel="stylesheet">
{style}</head><body>
<header class="band top"><div class="wrap">
<h1>Answers to research questions, straight from the Harvard Forest archive</h1>
<p>A tool that takes a question in plain words, finds the Harvard Forest datasets that can answer it, downloads them, writes and runs its own analysis, and replies with a short answer, a chart and the data it used. Every number in an answer was printed by that analysis code, and the code is kept for every answer.</p>
<p style="margin-top:10px">Below are its answers to {n_q} test questions. Each question was asked {per} times, to see whether the tool gives the same answer each time. The first answer is shown in full, with how the others began.</p>
</div></header>
{sections}
<section class="band" id="ask"><div class="wrap">
<h2>What I would like to ask you</h2>
<div class="yours ask"><ol>
<li>Is each answer right, as far as you can tell? Is anything misleading?</li>
<li>For each question, which datasets would you have used? Did it miss one?</li>
<li>Would an answer like this have saved the researcher who asked the question time?</li>
</ol></div>
</div></section>
</body></html>
"""


TEMPLATE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Answer agent results</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Archivo:wght@500;700&family=Source+Sans+3:wght@400;600&display=swap" rel="stylesheet">
<style>
/* VOICE work: a results report for a forest ecologist, calm and exact
   IDEA a field station data sheet: one band of hemlock green, plain white sheets beneath
   PICTURE the scorecard, one meter per measurement, run groups as rows
   COLOUR hemlock #12372a band, white sheets, ink #13201a, oak gold #d99a1e for the measured share
   TYPE Archivo 700 for titles, Source Sans 3 for text
   LAYOUT band with title and four figures, scorecard under it, then one sheet per question */
:root{{color-scheme:light dark;--bg:light-dark(#ffffff,#0c1713);--ink:light-dark(#13201a,#e6efe9);--soft:light-dark(#5b6b62,#9fb2a7);--rule:light-dark(#dfe6e1,#24362d);--band:#12372a;--gold:#d99a1e;--sheet:light-dark(#f5f8f6,#11201a)}}
:root[data-theme=light]{{color-scheme:light}}:root[data-theme=dark]{{color-scheme:dark}}
*{{box-sizing:border-box;min-width:0}}
body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 "Source Sans 3",system-ui,sans-serif;overflow-x:clip}}
h1,h2,h3{{font-family:Archivo,system-ui,sans-serif;line-height:1.1;letter-spacing:-.01em;text-wrap:balance}}
h1{{font-size:clamp(30px,4.4vw,46px);margin:0 0 12px}}
h2{{font-size:clamp(22px,2.6vw,28px);margin:0 0 18px}}
h3{{font-size:17px;margin:22px 0 8px}}
a{{color:inherit}}
.band{{padding-block:clamp(28px,4vw,56px);padding-inline:max(5vw,16px)}}
.wrap{{max-width:1180px;margin:0 auto}}
.top{{background:var(--band);color:#eef5f0}}
.top p{{max-width:70ch;margin:0;color:#cfe0d5}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(13em,1fr));gap:12px;margin-top:28px}}
.kpi{{border-top:3px solid var(--gold);padding-top:10px}}
.kpi b{{display:block;font:700 clamp(26px,3vw,34px)/1.1 Archivo,sans-serif;white-space:nowrap}}
.kpi span{{color:#cfe0d5;font-size:15px}}
.scroll{{overflow-x:auto}}
table{{border-collapse:collapse;width:100%;font-size:15px}}
th,td{{text-align:left;padding:9px 10px;border-bottom:1px solid var(--rule);vertical-align:top}}
th{{font-weight:600;color:var(--soft);font-size:14px}}
td.n,th.n{{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}}
tr.main td{{background:var(--sheet)}}
small{{color:var(--soft)}}
.meter{{height:8px;background:var(--rule);border-radius:4px;width:100%;min-width:70px;overflow:hidden}}
.meter span{{display:block;height:100%;background:var(--gold)}}
.mv{{font-size:14px;white-space:nowrap;font-variant-numeric:tabular-nums}}
.defs{{display:grid;grid-template-columns:repeat(auto-fit,minmax(16em,1fr));gap:4px 28px;margin-top:20px;color:var(--soft);font-size:15px}}
.defs p{{margin:4px 0}}.defs b{{color:var(--ink)}}
.q{{border-top:1px solid var(--rule)}}
.q:nth-of-type(even){{background:var(--sheet)}}
.qgrid{{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.1fr);gap:28px;align-items:start}}
.two{{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:28px;margin-top:10px}}
.ans{{font-size:17px;margin:0}}
.cav{{padding-left:20px;color:var(--soft);font-size:15px}}
figure{{margin:0}}figure img{{width:100%;height:auto;border:1px solid var(--rule);background:#fff;border-radius:4px}}
figcaption{{color:var(--soft);font-size:14px;margin-top:6px}}
details{{border-bottom:1px solid var(--rule);padding:8px 0}}
summary{{cursor:pointer;font-size:15px}}
details p{{font-size:15px;margin:8px 0 4px}}
.note{{color:var(--soft);font-size:15px}}
.yours{{border:2px dashed var(--gold);border-radius:6px;padding:16px 20px;margin-top:20px}}
.yours p{{margin:4px 0;color:var(--soft)}}
@media(max-width:800px){{.qgrid,.two{{grid-template-columns:minmax(0,1fr)}}}}
@media(max-width:600px){{table{{font-size:13px}}th,td{{padding:6px 4px}}}}
</style></head><body>
<header class="band top"><div class="wrap">
<h1>How the answer agent did on the test questions</h1>
<p>Each of the {n_q} test questions so far was given to the agent word for word, {per} times, with {model} on {when} (code version {code}). These are measurements of what the runs did. Whether the answers are right is the part only a person who knows the data can judge.</p>
<div class="kpis">{kpis}</div>
</div></header>

<section class="band" id="scorecard"><div class="wrap">
<h2>Scorecard</h2>
<div class="scroll"><table>
<thead><tr><th>Question</th><th>Model and date</th><th class="n">Runs</th><th>Finished</th><th>Used the core dataset</th><th>Same data each run</th><th>Numbers traced</th><th class="n">Median time</th><th class="n">Median cost</th></tr></thead>
<tbody>{rows}</tbody></table></div>
<div class="defs">
<p><b>Finished:</b> the agent ended by handing in a complete answer, with its datasets, chart and caveats.</p>
<p><b>Used the core dataset:</b> the run downloaded and analyzed a dataset that two AI judges, grading 100+ Harvard Forest datasets blind, both rated "core" for the question. A stand-in until you mark which datasets you would accept.</p>
<p><b>Same data each run:</b> how much the datasets analyzed overlap between repeats of the same question, from 0 (never the same) to 1 (always the same).</p>
<p><b>Numbers traced:</b> numbers in the answer that appear in what the agent's own scripts printed. It shows the numbers were computed, not that the analysis is right.</p>
</div>
<p class="note">Search used for these runs: {engines}.</p>
</div></section>

{sections}

<section class="band" id="yours"><div class="wrap">
<h2>What these results mean</h2>
<div class="yours"><p>To be written by Matei.</p></div>
</div></section>
</body></html>
"""

def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m hf_analyst.results", description=__doc__.splitlines()[0])
    ap.add_argument("folders", nargs="+", help="folders that hold run folders, such as runs")
    ap.add_argument("--batch", action="append", default=[], help="only this batch_id (repeatable)")
    ap.add_argument("--out", default="reports/results.html")
    ap.add_argument("--reader", action="store_true",
                    help="a short page for a researcher: answers first, no scorecard (one batch)")
    a = ap.parse_args(argv)
    runs = load_runs(*a.folders)
    if not runs:
        sys.exit("No runs of sme_1's three questions found in " + ", ".join(a.folders))
    if a.reader:
        used = build_reader(runs, a.out, a.batch[0] if a.batch else None)
        print(f"Wrote {a.out} from {used}")
        return
    main_group, groups = build(runs, a.out, set(a.batch))
    print(f"Wrote {a.out}")
    for (batch, model), n in groups.items():
        print(f"  {model:22s} {batch:24s} {n} runs{'  (headline)' if (batch, model) == main_group else ''}")


if __name__ == "__main__":
    main()
