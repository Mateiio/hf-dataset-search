"""Write the questions of the new training, validation and test sets, one batch at a time.

    python -m edisearch.measure.write_questions --set train --batch 1 --dry-run   prints the prompt; sends nothing
    python -m edisearch.measure.write_questions --set train --batch 1             writes one batch; prints its cost
    python -m edisearch.measure.write_questions --set train --batch 1 --reword    the rewording pass of that batch
    ... --reword --dry-run                                                        its prompt; sends nothing

The rules are data/testset_expansion.md, Step 2. The writer is a fresh Claude Opus 5.5
(WRITER) with no tools: each request holds only the writing rules of data/testset_ai.md,
Step 2, word for word (RULES, read from that file), the answer format (FORMAT), and the
`--show` text of one batch of EXPANSION_BATCH datasets (edisearch.measure.testset). It sees
no search results, no reports and no other question sets, and every batch gets the same
instruction.

A reply is accepted only if it has exactly one line per dataset of the batch, each with a
non-empty question in metadata terms (own_words) and a paraphrased one (different_words),
and every question in metadata terms shares at least OWN_MIN of its content words with the
dataset it is labelled with, which catches questions attached to the wrong dataset. A
rejected reply is sent again once with the same prompt; a second rejection stops.
Accepted questions are merged into the set's file (data/testset_<set>.jsonl), in the draw's
order. A batch already in the file is not sent again.

The rewording pass (data/testset_expansion.md, Step 3a): after a batch is written, its
paraphrased questions with an overlap above REWORD_ABOVE go once more to the same writer,
in one request: the instruction quoted in that step (REWORD, read from the file), the
writing rules, and for each dataset its `--show` text, the question, its overlap and its
words found in the dataset's text (testset.shared_words). A rewording replaces the draft
only if its overlap is lower. Each question is reworded at most once; every draft, its
rewording, both overlaps and the one kept go to data/testset_rewording.jsonl.

Every request, accepted or not, adds one line to data/testset_writing_log.jsonl: the set,
the batch, the model, the checksum of the prompt, the tokens, the cost and the time. The
cost uses the prices in PRICE_PER_MTOK. The reply itself is kept in local/expansion/replies/
(not in git; the question file holds what was accepted). A model does not give the same
reply twice, so the question files and this log are committed, like data/rewrites/.

Needs ANTHROPIC_API_KEY, read by edisearch.gateway from the environment or .env; no key
is printed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from datetime import date

from hf_search.settings import EXPANSION_OWN_MIN as OWN_MIN, TESTSET_DIFFERENT_MEAN_MAX as REWORD_ABOVE
from edisearch import gateway
from edisearch.measure import testset
from edisearch.paths import DATA, ROOT

# Claude Opus 5.5, the writer of the earlier AI-written sets. The [models] section of
# hf_search/settings.toml gets its entry from the agent track's next change; then this
# reads it from there.
WRITER = "claude-opus-5-5"
# USD per million tokens for WRITER: https://platform.claude.com/docs/en/about-claude/pricing,
# read 2027-01-01. Thinking is billed as output.
PRICE_PER_MTOK = {"input": 4.00, "output": 20.00}
MAX_TOKENS = 32000
ATTEMPTS = 2           # a rejected reply is sent again once, with the same prompt
LOG = DATA / "testset_writing_log.jsonl"
REWORDING = DATA / "testset_rewording.jsonl"
REWORD_SOURCE = DATA / "testset_expansion.md"
REPLIES = ROOT / "local" / "expansion" / "replies"
RULES_SOURCE = DATA / "testset_ai.md"
FORMAT = ("Answer with one JSON object per line, one line per dataset, in the order given, and "
          "nothing else: {\"dataset\": the id after the number in the dataset's ### line, "
          "\"own_words\": the own-words question, \"different_words\": the different-words question}.")


def rules() -> str:
    """The writing rules of data/testset_ai.md, Step 2: its quoted block, word for word."""
    text = RULES_SOURCE.read_text(encoding="utf-8")
    step = text[text.index("## Step 2."):text.index("## Step 3.")]
    quoted = [line for line in step.splitlines() if line.startswith(">")]
    return "\n".join(line[2:] if line.startswith("> ") else line[1:] for line in quoted).strip()


def reword_instruction() -> str:
    """The rewording instruction of data/testset_expansion.md, Step 3a: its quoted block, word for word."""
    text = REWORD_SOURCE.read_text(encoding="utf-8")
    step = text[text.index("## Step 3a."):text.index("## Step 4.")]
    quoted = [line for line in step.splitlines() if line.startswith(">")]
    return "\n".join(line[2:] if line.startswith("> ") else line[1:] for line in quoted).strip()


REWORD_FORMAT = ("Answer with one JSON object per line, one line per dataset, in the order given, and "
                 "nothing else: {\"dataset\": the id after the number in the dataset's ### line, "
                 "\"different_words\": the reworded question}.")


def prompt(which: str, batch: int) -> str:
    return f"{rules()}\n\n{FORMAT}\n\n{testset.show_text(which, batch)}"


def parse(reply: str, wanted: list[str], records: dict | None = None) -> list[dict]:
    """The questions of a reply, in the order of `wanted`; ValueError if any line is wrong.
    With `records` (series: record), also if a question in metadata terms does not fit the
    dataset it is labelled with (overlap below OWN_MIN)."""
    got = {}
    for line in reply.splitlines():
        line = line.strip()
        if not line or re.fullmatch(r"```\w*", line):
            continue
        q = json.loads(line)
        own, diff = str(q.get("own_words", "")).strip(), str(q.get("different_words", "")).strip()
        if not own or not diff:
            raise ValueError(f"an empty question for {q.get('dataset')}")
        if q.get("dataset") in got:
            raise ValueError(f"{q['dataset']} answered twice")
        got[q.get("dataset")] = {"dataset": q.get("dataset"), "own_words": own,
                                 "different_words": diff, "written_by": testset.WRITTEN_BY}
    if set(got) != set(wanted):
        missing, extra = sorted(set(wanted) - set(got)), sorted(set(got) - set(wanted))
        raise ValueError(f"missing {missing}, not in the batch {extra}")
    if records is not None:
        for s in wanted:
            o = testset.overlap(got[s]["own_words"], records[s])
            if o < OWN_MIN:
                raise ValueError(f"the question in metadata terms labelled {s} shares only {o:.2f} "
                                 f"of its words with that dataset")
    return [got[s] for s in wanted]


def merge(which: str, new: list[dict]) -> int:
    """Add questions to the set's file, in the draw's order. Returns how many the file holds."""
    rows = {q["dataset"]: q for q in testset.load_questions(which)}
    rows.update({q["dataset"]: q for q in new})
    order = [s for s in testset.datasets(which) if s in rows]
    path = testset.questions_path(which)
    path.write_text("".join(json.dumps(rows[s], ensure_ascii=False) + "\n" for s in order),
                    encoding="utf-8", newline="\n")
    return len(order)


def parse_reword(reply: str, wanted: list[str]) -> dict[str, str]:
    """{dataset: reworded question} of a reply; ValueError if any dataset is missing, extra or empty."""
    got = {}
    for line in reply.splitlines():
        line = line.strip()
        if not line or re.fullmatch(r"```\w*", line):
            continue
        q = json.loads(line)
        text = str(q.get("different_words", "")).strip()
        if not text:
            raise ValueError(f"an empty question for {q.get('dataset')}")
        if q.get("dataset") in got:
            raise ValueError(f"{q['dataset']} answered twice")
        got[q.get("dataset")] = text
    if set(got) != set(wanted):
        missing, extra = sorted(set(wanted) - set(got)), sorted(set(got) - set(wanted))
        raise ValueError(f"missing {missing}, not in the request {extra}")
    return got


def reworded(which: str) -> set[str]:
    """The datasets of a set whose paraphrased question has had its one rewording."""
    if not REWORDING.exists():
        return set()
    rows = [json.loads(l) for l in REWORDING.read_text(encoding="utf-8").splitlines() if l.strip()]
    return {r["dataset"] for r in rows if r["set"] == which}


def to_reword(which: str, batch: int) -> list[tuple[int, str, object, str, float]]:
    """(number, dataset, record, question, overlap) of the batch's paraphrased questions
    above REWORD_ABOVE that have not been reworded yet."""
    wanted = testset.in_batch(which, batch)
    qs = {q["dataset"]: q for q in testset.load_questions(which)}
    if not set(wanted) <= set(qs):
        raise SystemExit(f"batch {batch} of the {testset.SET_LABELS[which]} is not written yet")
    records, done, first = testset.by_series(), reworded(which), (batch - 1) * testset.BATCH + 1
    out = []
    for n, s in enumerate(wanted, first):
        q = qs[s]["different_words"]
        o = testset.overlap(q, records[s])
        if o > REWORD_ABOVE and s not in done:
            out.append((n, s, records[s], q, o))
    return out


def reword_prompt(items: list) -> str:
    blocks = []
    for n, s, rec, q, o in items:
        blocks += testset.dataset_text(n, s, rec) + [
            f"QUESTION: {q}",
            f"OVERLAP: {o:.2f}",
            f"WORDS FOUND IN THE DATASET'S TEXT: {', '.join(testset.shared_words(q, rec))}",
            ""]
    return f"{reword_instruction()}\n\n{rules()}\n\n{REWORD_FORMAT}\n\n" + "\n".join(blocks)


def cost(input_tokens: int, output_tokens: int) -> float:
    return (input_tokens * PRICE_PER_MTOK["input"] + output_tokens * PRICE_PER_MTOK["output"]) / 1e6


def write(which: str, batch: int) -> int:
    wanted = testset.in_batch(which, batch)
    done = {q["dataset"] for q in testset.load_questions(which)}
    if set(wanted) <= done:
        print(f"batch {batch} of the {testset.SET_LABELS[which]} is already written; nothing sent")
        return 0
    text = prompt(which, batch)
    records = testset.by_series()
    for attempt in range(1, ATTEMPTS + 1):
        reply, r, seconds = _send(text, f"{which}-{batch:02d}" + ("" if attempt == 1 else f"-try{attempt}"))
        try:
            questions = parse(reply, wanted, records) if r.stop_reason == "end_turn" else None
            error = "" if questions else f"stopped: {r.stop_reason}"
        except (ValueError, json.JSONDecodeError) as e:
            questions, error = None, str(e)[:300]
        _log("write", which, batch, len(wanted), text, r, seconds, questions is not None, error)
        if questions is not None:
            break
        print(f"not accepted, attempt {attempt} of {ATTEMPTS} ({error})")
    if questions is None:
        print(f"stopped; the replies are in local/expansion/replies/")
        return 1
    held = merge(which, questions)
    print(f"accepted; {testset.questions_path(which).relative_to(ROOT).as_posix()} now holds "
          f"{held} of {len(testset.datasets(which))} datasets")
    return 0


def _send(text: str, name: str):
    """(reply text, response, seconds) of one request to WRITER; the reply is kept in REPLIES."""
    gateway.load_env()
    why = gateway.problem(WRITER)
    if why:
        raise SystemExit(f"{WRITER} can't be used here: {why}")
    t0 = time.perf_counter()
    with gateway._claude().messages.stream(model=WRITER, max_tokens=MAX_TOKENS,
                                           thinking={"type": "adaptive"},
                                           messages=[{"role": "user", "content": text}]) as stream:
        r = stream.get_final_message()
    seconds = round(time.perf_counter() - t0, 1)
    reply = "".join(b.text for b in r.content if b.type == "text")
    REPLIES.mkdir(parents=True, exist_ok=True)
    (REPLIES / f"{name}.txt").write_text(reply, encoding="utf-8")
    return reply, r, seconds


def _log(step: str, which: str, batch: int, n: int, text: str, r, seconds: float,
         accepted: bool, error: str) -> None:
    usd = cost(r.usage.input_tokens, r.usage.output_tokens)
    entry = {"date": date.today().isoformat(), "step": step, "set": which, "batch": batch,
             "datasets": n, "model": WRITER,
             "prompt_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
             "input_tokens": r.usage.input_tokens, "output_tokens": r.usage.output_tokens,
             "usd": round(usd, 4), "seconds": seconds, "accepted": accepted, "error": error}
    with LOG.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(entry) + "\n")
    print(f"{testset.SET_LABELS[which]}, batch {batch}, {step}: {n} datasets, "
          f"{r.usage.input_tokens:,} input and {r.usage.output_tokens:,} output tokens, "
          f"${usd:.2f}, {seconds} s")


def reword(which: str, batch: int) -> int:
    items = to_reword(which, batch)
    if not items:
        print(f"batch {batch} of the {testset.SET_LABELS[which]}: no paraphrased question left to reword")
        return 0
    text = reword_prompt(items)
    wanted = [s for _, s, *_ in items]
    for attempt in range(1, ATTEMPTS + 1):
        reply, r, seconds = _send(text, f"{which}-{batch:02d}-reword" + ("" if attempt == 1 else f"-try{attempt}"))
        try:
            new = parse_reword(reply, wanted) if r.stop_reason == "end_turn" else None
            error = "" if new else f"stopped: {r.stop_reason}"
        except (ValueError, json.JSONDecodeError) as e:
            new, error = None, str(e)[:300]
        _log("reword", which, batch, len(items), text, r, seconds, new is not None, error)
        if new is not None:
            break
        print(f"not accepted, attempt {attempt} of {ATTEMPTS} ({error})")
    if new is None:
        print(f"stopped; the replies are in local/expansion/replies/")
        return 1
    qs = {q["dataset"]: q for q in testset.load_questions(which)}
    kept, rows = [], []
    for _, s, rec, draft, o in items:
        o2 = testset.overlap(new[s], rec)
        keep = "reworded" if o2 < o else "draft"
        rows.append({"set": which, "batch": batch, "dataset": s, "draft": draft, "draft_overlap": round(o, 3),
                     "reworded": new[s], "reworded_overlap": round(o2, 3), "kept": keep})
        if keep == "reworded":
            kept.append({**qs[s], "different_words": new[s]})
    with REWORDING.open("a", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    merge(which, kept)
    print(f"reworded {len(items)}; kept {len(kept)} rewordings (lower overlap), "
          f"{len(items) - len(kept)} drafts")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--set", required=True, choices=list(testset.EXPANSION))
    ap.add_argument("--batch", type=int, required=True)
    ap.add_argument("--reword", action="store_true", help="the rewording pass of a written batch")
    ap.add_argument("--dry-run", action="store_true", help="print the prompt; send nothing")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    if a.dry_run:
        print(reword_prompt(to_reword(a.set, a.batch)) if a.reword else prompt(a.set, a.batch))
        return 0
    return reword(a.set, a.batch) if a.reword else write(a.set, a.batch)


if __name__ == "__main__":
    sys.exit(main())
