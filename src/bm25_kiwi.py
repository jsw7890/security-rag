"""BM25용 Kiwi 토크나이저 (조문·항목코드 보호)."""

from __future__ import annotations

import re
from functools import lru_cache

from kiwipiepy import Kiwi

PROTECT_RE = re.compile(
    r"제\d+조(?:의\d+)?|\d+\.\d+\.\d+(?:\.\d+)?|(?:U|W|C|N|D|S|PC|HV|CA|P|A)-\d{1,3}"
)
SPLIT_RE = re.compile(
    r"(제\d+조(?:의\d+)?|\d+\.\d+\.\d+(?:\.\d+)?|(?:U|W|C|N|D|S|PC|HV|CA|P|A)-\d{1,3})"
)


@lru_cache(maxsize=1)
def _kiwi() -> Kiwi:
    return Kiwi()


def _kiwi_forms(fragment: str) -> list[str]:
    kiwi = _kiwi()
    out: list[str] = []
    for t in kiwi.tokenize(fragment):
        form = (t.form or t.lemma or "").strip()
        if not form or form in ("SF", "SP", "SS", "SE", "SO", "SW"):
            continue
        if len(form) == 1 and not form.isalnum():
            continue
        out.append(form)
    return out


def kiwi_tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    for part in SPLIT_RE.split(text):
        if not part or not part.strip():
            continue
        if PROTECT_RE.fullmatch(part.strip()):
            tokens.append(part.strip())
        else:
            tokens.extend(_kiwi_forms(part))
    return tokens