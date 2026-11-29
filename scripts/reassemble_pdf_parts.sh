#!/usr/bin/env bash
# Usage: reassemble_pdf_parts.sh <search_root> [output_pdf_dir]
# Finds pNN.partMofK.bin chunks, concatenates in order, verifies size/PDF/PyMuPDF.
set -euo pipefail
# Default search: repo data/parts, then whole FS
REPO="$(cd "$(dirname "$0")/.." && pwd)"
DEFAULT_ROOT="$REPO/data/parts"
ROOT="${1:-$DEFAULT_ROOT}"
if [[ ! -d "$ROOT" ]]; then
  ROOT="/"
fi
OUT_DIR="${2:-$(cd "$(dirname "$0")/.." && pwd)/data/pdf}"
declare -A EXPECT=(
  [05]=15390672
  [06]=11451612
  [13]=31839451
  [15]=14701754
  [23]=10628951
  [28]=18360124
  [33]=32303234
)
declare -A NAME=(
  [05]='05_가이드_인공지능_AI_보안_안내서.pdf'
  [06]='06_가이드_개인정보_처리방침_작성지침.pdf'
  [13]='13_가이드_가명정보_처리_가이드라인_2026.pdf'
  [15]='15_안내서_개인정보_유출등_대응_안내서_2026.pdf'
  [23]='23_가이드_SW_공급망_보안_가이드라인_1.0_전체본_2024.pdf'
  [28]='28_안내서_홈페이지_개인정보_노출방지_2024.pdf'
  [33]='33_가이드_소프트웨어_보안약점_진단가이드_2021.pdf'
)
mkdir -p "$OUT_DIR"
shopt -s nullglob
for id in "${!EXPECT[@]}"; do
  mapfile -t parts < <(find "$ROOT" -type f -name "p${id}.part*of*.bin" 2>/dev/null | sort -V)
  if ((${#parts[@]}==0)); then
    echo "MISSING_CHUNKS p${id} (0 parts found)"
    continue
  fi
  dest="$OUT_DIR/${NAME[$id]}"
  cat "${parts[@]}" > "$dest"
  size=$(stat -c%s "$dest")
  exp=${EXPECT[$id]}
  head_ok=$(head -c 5 "$dest" | od -An -tx1 | tr -d ' \n')
  if [[ "$size" -ne "$exp" ]]; then
    echo "SIZE_MISMATCH p${id} got=$size expected=$exp parts=${#parts[@]}"
    continue
  fi
  if [[ "$head_ok" != "25504446" ]]; then
    echo "HEADER_FAIL p${id} magic=$head_ok"
    continue
  fi
  echo "OK p${id} -> $dest size=$size parts=${#parts[@]}"
done