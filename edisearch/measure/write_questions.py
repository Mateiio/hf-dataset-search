"""Write the questions of the new training, validation and test sets, one batch at a time.

    python -m edisearch.measure.write_questions --set train --batch 1 --dry-run   prints the prompt; sends nothing
    python -m edisearch.measure.write_questions --set train --batch 1             writes one batch; prints its cost

The rules are data/testset_expansion.md, Step 2. The writer is a fresh Claude Opus 5.5
(WRITER) with no tools: each request holds only the writing rules of data/testset_ai.md,
Step 2, word for word (RULES, read from that file), the answer format (FORMAT), and the
`--show` text of one batch of EXPANSION_BATCH datasets (edisearch.measure.testset). It sees
no search results, no reports and no other question sets, and every batch gets the same
instruction.

A reply is accepted only if it has exactly one line per dataset of the batch, each with a
non-empty question in metadata terms (own_words) and a paraphrased one (different_words).
Accepted questions are merged into the set's file (data/testset_<set>.jsonl), in the draw's
order. A batch already in the file is not sent again.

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
LOG = DATA / "testset_writing_log.jsonl"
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


def prompt(which: str, batch: int) -> str:
    return f"{rules()}\n\n{FORMAT}\n\n{testset.show_text(which, batch)}"


def parse(reply: str, wanted: list[str]) -> list[dict]:
    """The questions of a reply, in the order of `wanted`; ValueError if any line is wrong."""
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


def cost(input_tokens: int, output_tokens: int) -> float:
    return (input_tokens * PRICE_PER_MTOK["input"] + output_tokens * PRICE_PER_MTOK["output"]) / 1e6


def write(which: str, batch: int) -> int:
    wanted = testset.in_batch(which, batch)
    done = {q["dataset"] for q in testset.load_questions(which)}
    if set(wanted) <= done:
        print(f"batch {batch} of the {testset.SET_LABELS[which]} is already written; nothing sent")
        return 0
    text = prompt(which, batch)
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
    (REPLIES / f"{which}-{batch:02d}.txt").write_text(reply, encoding="utf-8")
    usd = cost(r.usage.input_tokens, r.usage.output_tokens)
    try:
        questions = parse(reply, wanted) if r.stop_reason == "end_turn" else None
        error = "" if questions else f"stopped: {r.stop_reason}"
    except (ValueError, json.JSONDecodeError) as e:
        questions, error = None, str(e)[:300]
    entry = {"date": date.today().isoformat(), "set": which, "batch": batch, "datasets": len(wanted),
             "model": WRITER, "prompt_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
             "input_tokens": r.usage.input_tokens, "output_tokens": r.usage.output_tokens,
             "usd": round(usd, 4), "seconds": seconds, "accepted": questions is not None, "error": error}
    with LOG.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(entry) + "\n")
    print(f"{testset.SET_LABELS[which]}, batch {batch}: {len(wanted)} datasets, "
          f"{r.usage.input_tokens:,} input and {r.usage.output_tokens:,} output tokens, "
          f"${usd:.2f}, {seconds} s")
    if questions is None:
        print(f"not accepted ({error}); the reply is in {(REPLIES / f'{which}-{batch:02d}.txt').relative_to(ROOT).as_posix()}")
        return 1
    held = merge(which, questions)
    print(f"accepted; {testset.questions_path(which).relative_to(ROOT).as_posix()} now holds "
          f"{held} of {len(testset.datasets(which))} datasets")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--set", required=True, choices=list(testset.EXPANSION))
    ap.add_argument("--batch", type=int, required=True)
    ap.add_argument("--dry-run", action="store_true", help="print the prompt; send nothing")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    if a.dry_run:
        print(prompt(a.set, a.batch))
        return 0
    return write(a.set, a.batch)


if __name__ == "__main__":
    sys.exit(main())
