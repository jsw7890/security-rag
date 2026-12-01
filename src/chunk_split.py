"""청크 분할: item/law 1,200 토큰 초과 시 헤더 복제."""

from __future__ import annotations

import re

from src.chunk_common import approx_tokens, count_tokens

ITEM_SPLIT_TOK = 1200
LAW_SPLIT_TOK = 1200
ANNEX_ROW_GROUP = 25


def _tok(n: str) -> int:
    return count_tokens(n)


def split_with_header(header: str, body: str, max_tok: int = ITEM_SPLIT_TOK) -> list[str]:
    """header를 모든 조각 앞에 붙인다."""
    full = f"{header}\n\n{body}".strip()
    if _tok(full) <= max_tok:
        return [full]
    paras = [p for p in re.split(r"\n\n+", body) if p.strip()]
    if not paras:
        paras = [body]
    out: list[str] = []
    buf: list[str] = []
    for para in paras:
        candidate_body = "\n\n".join(buf + [para])
        candidate = f"{header}\n\n{candidate_body}".strip()
        if _tok(candidate) > max_tok and buf:
            out.append(f"{header}\n\n" + "\n\n".join(buf).strip())
            buf = [para]
        else:
            buf.append(para)
    if buf:
        out.append(f"{header}\n\n" + "\n\n".join(buf).strip())
    # still oversized: hard split by chars
    final: list[str] = []
    for piece in out:
        if _tok(piece) <= max_tok:
            final.append(piece)
            continue
        text = piece
        while text:
            if _tok(text) <= max_tok:
                final.append(text)
                break
            cut = int(len(text) * max_tok / max(_tok(text), 1))
            cut = max(cut, len(text) // 3)
            final.append(text[:cut].strip())
            tail = text[cut - 200 :].strip() if cut > 200 else ""
            text = (header + "\n\n" + tail + text[cut:]).strip() if tail else text[cut:].strip()
    return final


def split_annex_text(head: str, body: str, max_tok: int = LAW_SPLIT_TOK) -> list[str]:
    lines = body.splitlines()
    if not lines:
        return [f"{head}\n{body}".strip()]
    if any(ln.strip().startswith("|") for ln in lines):
        rows = [ln for ln in lines if ln.strip().startswith("|")]
        if rows:
            head_rows = rows[:2]
            data = rows[2:] if len(rows) > 2 and "---" in rows[1] else rows[1:]
            out: list[str] = []
            prefix = head + "\n" + "\n".join(head_rows)
            for i in range(0, len(data), ANNEX_ROW_GROUP):
                group = data[i : i + ANNEX_ROW_GROUP]
                body_part = "\n".join(group)
                for piece in split_with_header(prefix.strip(), body_part, max_tok):
                    out.append(piece)
            return out or [f"{head}\n{body}".strip()]
    header_rows: list[str] = []
    data_rows: list[str] = []
    for ln in lines:
        if not ln.strip():
            continue
        if not data_rows and (ln.count("\t") > 1 or "구분" in ln or "항목" in ln):
            header_rows.append(ln)
        else:
            data_rows.append(ln)
    if not data_rows:
        return split_with_header(head, body, max_tok)
    out: list[str] = []
    prefix = head + "\n" + "\n".join(header_rows)
    for i in range(0, len(data_rows), ANNEX_ROW_GROUP):
        group = data_rows[i : i + ANNEX_ROW_GROUP]
        body_part = "\n".join(group)
        for piece in split_with_header(prefix.strip(), body_part, max_tok):
            out.append(piece)
    return out


def finalize_tokens(texts: list[str]) -> list[tuple[str, int]]:
    return [(t, count_tokens(t)) for t in texts]