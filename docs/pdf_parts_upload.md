# 분할 PDF 조각 업로드

감독(Aside) → Cloud Worker로 `pNN.partMofK.bin` 조각을 보낼 때, VM에서 아래 경로에 두면 됩니다.

```
/agent/repos/tmp-62c94b9fe0ab2a01/data/parts/
```

합치기:

```bash
cd /agent/repos/tmp-62c94b9fe0ab2a01
chmod +x scripts/reassemble_pdf_parts.sh
./scripts/reassemble_pdf_parts.sh data/parts
```

`data/` 전체는 gitignore — 조각·PDF는 커밋하지 않습니다.