#!/usr/bin/env bash
# Phase 0: 조각 또는 PDF 도착 감지 (워커에서 주기 실행용)
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
PARTS="$REPO/data/parts"
PDF="$REPO/data/pdf"
echo "=== $(date -Is) watch_phase0_pdfs ==="
echo "parts:"
find "$PARTS" -type f -name 'p*.part*of*.bin' 2>/dev/null | sort -V || true
echo "pdf targets:"
for f in 05_가이드_인공지능_AI_보안_안내서.pdf \
  06_가이드_개인정보_처리방침_작성지침.pdf \
  13_가이드_가명정보_처리_가이드라인_2026.pdf \
  15_안내서_개인정보_유출등_대응_안내서_2026.pdf \
  23_가이드_SW_공급망_보안_가이드라인_1.0_전체본_2024.pdf \
  28_안내서_홈페이지_개인정보_노출방지_2024.pdf \
  33_가이드_소프트웨어_보안약점_진단가이드_2021.pdf; do
  p="$PDF/$f"
  if [[ -f "$p" ]]; then printf "OK %s %s\n" "$f" "$(stat -c%s "$p")"
  else printf "MISSING %s\n" "$f"
  fi
done
part_n=$(find "$PARTS" -type f -name 'p*.part*of*.bin' 2>/dev/null | wc -l)
if [[ "$part_n" -gt 0 ]]; then
  "$REPO/scripts/reassemble_pdf_parts.sh" "$PARTS"
fi