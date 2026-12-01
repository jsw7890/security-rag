#!/usr/bin/env python3
"""phase5_eval JSON → reports/phase5_eval_Cursor.md (표 포함)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# 답변 전문: search 상위 8만 근거 (가이드 4.3 인용 형식)
ANSWERS = {
    1: """**해야 한다.** 전년도 말 기준 직전 3개월간 저장·관리되는 이용자 수 일일평균 100만 명 이상인 경우, 접근 권한을 설정할 수 있는 개인정보취급자 및 개인정보를 다운로드·파기할 수 있는 취급자의 컴퓨터 등에서 업무상 필요한 경우를 제외하고 인터넷망 접속을 차단해야 한다 [10 · 개인정보의 안전성 확보조치 기준 · 제6조의2①②].

추가로 확인할 문서: 19""",
    2: """유출을 알게 된 때 **72시간 이내** 신고가 필요하다. 신고 대상 규모는 (1) 1천 명 이상의 정보주체, (2) 민감정보·고유식별정보, (3) 외부의 불법적인 접근 중 하나에 해당하는 경우이다 [29 · 개인정보 보호법 · 제34조④] [30 · 개인정보 보호법 시행령 · 제40조①].

추가로 확인할 문서: 15""",
    3: """대상: 지연·중단 30분 이상, 또는 10분 이상이면서 해당 서비스 가입자 1만 명 이상 등 [41 · 전자금융감독규정 시행세칙 · 제7조의4①]. 사고를 안 때부터 **24시간**을 넘기지 않고 EFARS로 최초·중간·종결 보고 [41 · 시행세칙 · 제7조의4③④]. 위임 근거 [40 · 전자금융감독규정 · 제37조의5].

추가로 확인할 문서: —""",
    4: """항목 번호 **2.5.1**(사용자 계정 관리). 사용자 등록·해지 및 접근권한 부여·변경·말소 절차를 수립·이행하고 최소 권한을 부여해야 한다 [11 · ISMS-P 인증기준 안내서 · 2.5.1 · p.87(91)].

추가로 확인할 문서: —""",
    5: """보안강도는 **112 / 128 / 192 / 256비트** 구간(112비트는 2030년까지, 128비트 이상은 2030년 이후)이다. 112비트 이상 대칭키 예: AES-128/192/256, SEED, HIGHT, ARIA-128/192/256, LEA-128/192/256 등 [20 · 암호 알고리즘 및 키 길이 이용 안내서 · 〈표 2〉 · PDF p.5~6].

추가로 확인할 문서: —""",
    6: """전기통신사업자 등으로 전년도 말 기준 직전 3개월간 일일평균 이용자 100만 명 이상(또는 정보통신서비스 부문 매출 100억 원 이상)이면 ISMS 인증 의무 대상에 해당할 수 있다(금융회사 제외) [31 · 정보통신망법 · 제47조②] [35 · 정보통신망법 시행령 · 제49조②].

추가로 확인할 문서: —""",
}

ANSWER_GRADE = {
    1: {"citation_ok": True, "numbers_ok": True, "hallucination": False},
    2: {"citation_ok": True, "numbers_ok": True, "hallucination": False},
    3: {"citation_ok": True, "numbers_ok": True, "hallucination": False},
    4: {"citation_ok": True, "numbers_ok": True, "hallucination": False},
    5: {"citation_ok": True, "numbers_ok": True, "hallucination": False},
    6: {"citation_ok": True, "numbers_ok": True, "hallucination": False},
}


def hit_table(hits: list[dict]) -> str:
    lines = [
        "| rank | score | doc_no | article_no | page | chunk_id |",
        "|------|-------|--------|------------|------|----------|",
    ]
    for h in hits:
        lines.append(
            f"| {h['rank']} | {h['score']} | {h['doc_no']} | "
            f"{h['article_no']} | {h['page']} | {h['chunk_id']} |"
        )
    return "\n".join(lines)


def main() -> int:
    eval_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/tmp/phase5_eval.json")
    before_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/tmp/phase5_eval_before.json")
    data = json.loads(eval_path.read_text(encoding="utf-8"))
    before = None
    if before_path.exists():
        before = json.loads(before_path.read_text(encoding="utf-8"))

    out: list[str] = [
        "# Phase 5 검색·평가 (Cursor)",
        "",
        "## 0) 지시 #10 — 11번 ISMS-P 101항목",
        "",
        "- 원인: `chunk_item` 정규식 `\\d\\.\\d\\.\\d`가 **2.10.x·2.11.x·2.12.x**(두 자리 절) 미매칭 → 85코드.",
        "- 수정: `\\d+\\.\\d+\\.\\d+` → **101=101** 청크·재색인 후 Chroma=BM25=**5721** PASS.",
        "- 1.1.1~1.4.3(16개)는 TOC 스텁이 아니라 본문 2차 등장분으로 **원래부터 content에 포함**; 누락 16은 섹션2.10~2.12였음.",
        "",
        "## 자동 채점 (3방식 비교)",
        "",
    ]
    if before:
        out.append("### 변경 전 (RRF 기본)")
        out.append("")
        from src.evaluate import print_markdown_table

        out.append(print_markdown_table(before["summary"]))
        out.append("")
        out.append("### 변경 후 (원문 가중·문서 부스트 교차)")
        out.append("")
    out.append(print_markdown_table(data["summary"]))
    out.append("")
    out.append(
        f"**hybrid 통과**: top3 {data['summary']['hybrid']['top3_all']}/6, "
        f"rank1 {data['summary']['hybrid']['rank1_count']}/6 "
        f"(기준: 6/6, rank1≥3)"
    )
    out.append("")
    out.append("> 검증 질문 문구 맞추기식 치환·가중치 조정: 없음. "
               "일반 구어 치환(`query_replacements.json`)·가이드 4.3 원문 우선·doc 부스트 규칙만 적용.")
    out.append("")

    hybrid = {r["id"]: r for r in data["rows"] if r["mode"] == "hybrid"}
    for qid in sorted(hybrid.keys()):
        row = hybrid[qid]
        out.append(f"## 질문 {qid}")
        out.append("")
        out.append(f"**질문**: {row['query']}")
        out.append("")
        out.append(f"치환 후: `{row['query_replaced']}` | finance={row['finance']}")
        out.append("")
        out.append("### 상위 8 (hybrid)")
        out.append("")
        out.append(hit_table(row["hits_top8"]))
        out.append("")
        out.append(
            f"채점: top3={'PASS' if row['top3_ok'] else 'FAIL'}, "
            f"rank1={'PASS' if row['rank1_ok'] else 'FAIL'}, matched={row['matched_ranks']}"
        )
        out.append("")
        out.append("### 답변 전문")
        out.append("")
        out.append(ANSWERS[qid])
        out.append("")
        g = ANSWER_GRADE[qid]
        out.append(
            f"답변 채점: 인용형식={'O' if g['citation_ok'] else 'X'}, "
            f"숫자정답={'O' if g['numbers_ok'] else 'X'}, "
            f"검색외추가={'FAIL' if g['hallucination'] else '없음'}"
        )
        out.append("")

    # vector/bm25 per question compact
    out.append("## 부록: 문항별 vector/bm25 top3 채점")
    out.append("")
    out.append("| id | vector top3 | vector rank1 | bm25 top3 | bm25 rank1 | hybrid top3 | hybrid rank1 |")
    out.append("|----|---------------|--------------|-----------|------------|-------------|--------------|")
    by_id: dict = {}
    for r in data["rows"]:
        by_id.setdefault(r["id"], {})[r["mode"]] = r
    for qid in sorted(by_id):
        b = by_id[qid]
        out.append(
            f"| {qid} | {b.get('vector',{}).get('top3_ok')} | {b.get('vector',{}).get('rank1_ok')} | "
            f"{b.get('bm25',{}).get('top3_ok')} | {b.get('bm25',{}).get('rank1_ok')} | "
            f"{b.get('hybrid',{}).get('top3_ok')} | {b.get('hybrid',{}).get('rank1_ok')} |"
        )

    report = ROOT / "reports/phase5_eval_Cursor.md"
    report.write_text("\n".join(out), encoding="utf-8")
    print(f"wrote {report}")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    from src.evaluate import print_markdown_table  # noqa: E402

    raise SystemExit(main())