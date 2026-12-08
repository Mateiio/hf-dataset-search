"""Replace protected people's names with a code name, such as sme_1.

Some people who advise this project are also authors in the data archive, so
their names reach the model through dataset descriptions. Every text the agent's
tools return goes through pseudonymize(), so runs never record those names.

The names themselves are not in this file: only a fingerprint (salted SHA-256,
first 24 hex digits) of each written form, lower case, hyphens and full stops
read as spaces. To protect a new name, add the fingerprints of its forms:

    python -m hf_analyst.names "First Last"       prints the fingerprints to add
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


if __name__ == "__main__":
    for form in sys.argv[1:]:
        print(f'    "{fingerprint(form)}": "sme_N",   # {len(form.split())} words')
