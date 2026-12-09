"""Replace protected people's names with a code name, such as sme_1.

Some people who advise this project are also authors in the data archive. The
EML parser (`hf_search.eml.parse`) passes every record through pseudonymize_record(),
so data/records.json and data/records.jsonl.gz never hold those names.

The names themselves are not in this file: only a fingerprint (salted SHA-256,
first 24 hex digits) of each written form, lower case, hyphens and full stops
read as spaces. To protect a new name, add the fingerprints of its forms:

    python -m hf_search.names "First Last"    prints the fingerprints to add
    python -m hf_search.names --scrub         applies the list to the shipped data files

Keep PROTECTED the same as in `hf_analyst/names.py` (the agent's copy).
"""
from __future__ import annotations

import hashlib
import re
import sys

SALT = "hf-names:"

# fingerprint of a written form -> code name
PROTECTED = {
    "6abaf3bdc0e63b9aa79fd71c": "sme_1",   # first, middle and last name
    "3cbb50d7356f88a590e6347c": "sme_1",   # middle and last name
    "e29c34671ca95a4e6aaef343": "sme_1",   # initial, middle and last name
    "2024fbfe77fc50b3fbc8f932": "sme_1",   # last name
}
MAX_WORDS = 3

_WORD = re.compile(r"[A-Z][A-Za-z']*\.?")
_GAP = re.compile(r"[ \t-]+")


def fingerprint(form: str) -> str:
    norm = " ".join(re.sub(r"[-.]", " ", form).lower().split())
    return hashlib.sha256((SALT + norm).encode()).hexdigest()[:24]


def pseudonymize(text: str) -> str:
    """The text with every protected name, in any of its fingerprinted forms, replaced
    by its code name. Longer forms win: "First Middle Last" becomes one code name."""
    if not text:
        return text
    words = list(_WORD.finditer(text))
    out, pos, i = [], 0, 0
    while i < len(words):
        hit = None
        for n in range(min(MAX_WORDS, len(words) - i), 0, -1):
            span = words[i:i + n]
            # words must be next to each other, separated only by spaces or hyphens
            if any(not _GAP.fullmatch(text[a.end():b.start()]) for a, b in zip(span, span[1:])):
                continue
            form = text[span[0].start():span[-1].end()].rstrip(".")
            code = PROTECTED.get(fingerprint(form.removesuffix("'s")))
            if code:
                hit = (span[0].start(), span[0].start() + len(form.removesuffix("'s")), code, n)
                break
        if hit:
            a, b, code, n = hit
            out.append(text[pos:a] + code)
            pos, i = b, i + n
        else:
            i += 1
    return "".join(out) + text[pos:]


def pseudonymize_any(x):
    """The same value with pseudonymize() applied to every string inside it."""
    if isinstance(x, str):
        return pseudonymize(x)
    if isinstance(x, list):
        return [pseudonymize_any(v) for v in x]
    if isinstance(x, dict):
        return {k: pseudonymize_any(v) for k, v in x.items()}
    return x


def pseudonymize_record(rec):
    """An eml.Record with every text field pseudonymized."""
    from hf_search.eml import Record
    return Record.from_dict(pseudonymize_any(rec.dict()))


def scrub() -> int:
    """Apply PROTECTED to the shipped data files, as a fresh parse would, and
    re-embed the datasets whose embedded text changed. Needs Ollama only then."""
    import gzip
    import json

    import numpy as np

    from hf_search import corpus, eml, ollama
    from hf_search.paths import EMBEDDING_IDS, EMBEDDINGS, RECORDS
    from edisearch.index import store

    if not ollama.available():   # check first: records and vectors must change together
        raise ollama.OllamaUnavailable()

    def rewrite_json() -> list:
        rows = json.loads(RECORDS.read_text(encoding="utf-8"))
        new = pseudonymize_any(rows)
        RECORDS.write_text(json.dumps(new, ensure_ascii=False), encoding="utf-8")
        return [(a, b) for a, b in zip(rows, new) if a != b]

    def rewrite_jsonl() -> list:
        with gzip.open(store.RECORDS_PACKED, "rt", encoding="utf-8") as f:
            rows = [json.loads(l) for l in f]
        new = pseudonymize_any(rows)
        with open(store.RECORDS_PACKED, "wb") as raw, \
                gzip.GzipFile(fileobj=raw, mode="wb", compresslevel=9, mtime=0) as g:
            for r in new:
                g.write((json.dumps(r, ensure_ascii=False) + "\n").encode("utf-8"))
        return [(a, b) for a, b in zip(rows, new) if a != b]

    def reembed(changed, vectors, ids_file, dtype) -> list:
        ids = json.loads(ids_file.read_text(encoding="utf-8"))
        redo = [b for a, b in changed
                if corpus.semantic_doc(eml.Record.from_dict(a))
                != corpus.semantic_doc(eml.Record.from_dict(b))]
        if not redo:
            return []
        V = np.load(vectors)
        for r in redo:
            v = np.asarray(ollama.embed([corpus.semantic_doc(eml.Record.from_dict(r))])[0],
                           dtype="float32")
            V[ids.index(r["id"])] = (v / (np.linalg.norm(v) + 1e-12)).astype(dtype)
        np.save(vectors, V)
        return [r["id"] for r in redo]

    for name, rewrite, vectors, ids_file, dtype in [
            (RECORDS.name, rewrite_json, EMBEDDINGS, EMBEDDING_IDS, "float32"),
            (store.RECORDS_PACKED.name, rewrite_jsonl, store.EMBEDDINGS_PACKED,
             store.EMBEDDING_IDS, "float16")]:
        changed = rewrite()
        redone = reembed(changed, vectors, ids_file, dtype)
        print(f"{name}: {len(changed)} records changed; re-embedded {len(redone)}: "
              f"{', '.join(redone)}")
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["--scrub"]:
        sys.exit(scrub())
    for form in sys.argv[1:]:
        print(f'    "{fingerprint(form)}": "sme_N",   # {len(form.split())} words')
