"""안내서형 청크 분할: 800~1,200 목표, 오버랩 150~200, 표 행 묶음."""

from __future__ import annotations

import re

from src.chunk_common import count_tokens

GUIDE_MAX_TOK = 1200
GUIDE_HARD_CAP = 1500
GUIDE_OVERLAP = 180
TABLE_ROW_GROUP = 20


def _tok(text: str) -> int:
    return count_tokens(text)


def _markdown_table_blocks(body: str) -> list[tuple[str, str]]:
    """(kind, text) kind in table|text"""
    lines = body.splitlines()
    blocks: list[tuple[str, str]] = []
    buf: list[str] = []
    kind = "text"

    def flush() -> None:
        nonlocal buf, kind
        if buf:
            blocks.append((kind, "\n".join(buf).strip()))
            buf = []

    for ln in lines:
        is_table = "|" in ln and not ln.strip().startswith("![")
        if is_table or (kind == "table" and ln.strip().startswith("|")):
            if kind == "text" and buf:
                flush()
            kind = "table"
            buf.append(ln)
        else:
            if kind == "table" and buf:
                flush()
            kind = "text"
            if ln.strip() or buf:
                buf.append(ln)
    flush()
    return blocks


def _split_table_block(prefix: str, table_md: str, max_tok: int) -> list[str]:
    rows = [r for r in table_md.splitlines() if r.strip()]
    if len(rows) <= 2:
        return [f"{prefix}\n\n{table_md}".strip()]
    header = rows[0]
    sep = rows[1] if re.match(r"^\|[\s\-:|]+\|$", rows[1].strip()) else None
    data_start = 2 if sep else 1
    data = rows[data_start:]
    head_block = "\n".join(rows[:data_start])
    out: list[str] = []
    for i in range(0, len(data), TABLE_ROW_GROUP):
        group = data[i : i + TABLE_ROW_GROUP]
        piece = f"{prefix}\n\n{head_block}\n" + "\n".join(group)
        if _tok(piece) > GUIDE_HARD_CAP:
            for sub in split_with_overlap(prefix, "\n".join(group), max_tok):
                out.append(sub)
        else:
            out.append(piece.strip())
    return out


def split_with_overlap(header: str, body: str, max_tok: int = GUIDE_MAX_TOK) -> list[str]:
    """문단 우선 분할 + 하드 캡 시 문자 절단 + 오버랩."""
    full = f"{header}\n\n{body}".strip()
    if _tok(full) <= max_tok:
        return [full]
    paras = [p for p in re.split(r"\n\n+", body) if p.strip()]
    if not paras:
        paras = [body]
    chunks: list[str] = []
    buf: list[str] = []
    for para in paras:
        cand = f"{header}\n\n" + "\n\n".join(buf + [para])
        if _tok(cand) > max_tok and buf:
            chunks.append(f"{header}\n\n" + "\n\n".join(buf).strip())
            buf = [para]
        else:
            buf.append(para)
    if buf:
        chunks.append(f"{header}\n\n" + "\n\n".join(buf).strip())

    final: list[str] = []
    for piece in chunks:
        if _tok(piece) <= GUIDE_HARD_CAP:
            final.append(piece)
            continue
        text = piece
        header_only = header
        while text and _tok(text) > GUIDE_HARD_CAP:
            cut = int(len(text) * max_tok / max(_tok(text), 1))
            cut = max(cut, len(text) // 4)
            part = text[:cut].strip()
            final.append(part)
            overlap = text[max(0, cut - GUIDE_OVERLAP * 4) : cut]
            text = (header_only + "\n\n" + overlap + text[cut:]).strip()
        if text:
            final.append(text)
    return final


def split_guide_body(header: str, body: str) -> list[str]:
    """표/본문 블록별 분할 후 병합."""
    blocks = _markdown_table_blocks(body)
    out: list[str] = []
    text_acc: list[str] = []
    for kind, block in blocks:
        if kind == "text":
            text_acc.append(block)
            continue
        if text_acc:
            merged = "\n\n".join(text_acc)
            out.extend(split_with_overlap(header, merged))
            text_acc = []
        out.extend(_split_table_block(header, block, GUIDE_MAX_TOK))
    if text_acc:
        out.extend(split_with_overlap(header, "\n\n".join(text_acc)))
    # 최종 1500 초과 재분할
    safe: list[str] = []
    for piece in out:
        if _tok(piece) <= GUIDE_HARD_CAP:
            safe.append(piece)
        else:
            body_part = piece.split("\n\n", 1)[-1] if "\n\n" in piece else piece
            safe.extend(split_with_overlap(header, body_part, GUIDE_MAX_TOK - _tok(header) - 4))
    return safe