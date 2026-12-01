"""법령 청크 조문 경계 검사."""

from __future__ import annotations

import re

LAW_START = re.compile(r"^(제\d+조(?:의\d+)?|\[?별표|【별표)")
MID_END = re.compile(
    r"(하여야|하고\s*있으며|다음\s*각\s*호|및\s*$|또는\s*$|에서\s*$)\s*$"
)


def law_chunk_start_ok(text: str, chunk_type: str | None = None) -> bool:
    t = (text or "").lstrip()
    if chunk_type == "annex":
        if t.startswith("|") or t.startswith("■") or "별표" in t[:120]:
            return True
    if LAW_START.match(t[:80]):
        return True
    return bool(re.match(r"^제\d+조", t[:40]))


def law_chunk_end_ok(text: str) -> bool:
    body = text.split("\n", 1)[-1].strip()
    tail = body[-60:] if body else ""
    if not tail:
        return True
    if re.search(r"[①-⑳]\s*및\s*$", tail):
        return True
    if "다음과 같이 개정" in text[:400]:
        return True
    if MID_END.search(tail):
        return False
    return True


def validate_law_chunk(text: str, chunk_type: str | None = None) -> list[str]:
    issues: list[str] = []
    if not law_chunk_start_ok(text, chunk_type):
        issues.append("bad_start")
    if chunk_type != "annex" and not law_chunk_end_ok(text):
        issues.append("mid_end")
    return issues


def self_test() -> list[tuple[str, bool, list[str]]]:
    good = (
        "제34조(개인정보 유출등의 통지ㆍ신고) ① 개인정보처리자는 …\n"
        "…하여야 한다."
    )
    bad_start = "① 개인정보처리자는 중간부터 시작한다.\n끝."
    bad_end = (
        "제15조(예시) ① 다음 각 호의 어느 하나에 해당하는 자는\n"
        "개인정보를 처리하여야"
    )
    cases = [
        ("good", good, validate_law_chunk(good)),
        ("bad_start", bad_start, validate_law_chunk(bad_start)),
        ("bad_end", bad_end, validate_law_chunk(bad_end)),
    ]
    return [
        (name, len(issues) == 0, issues)
        for name, _, issues in cases
    ]