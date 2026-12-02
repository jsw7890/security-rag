# Phase A 검색 ablation (1라운드)

| config | top1 | top3 | MRR | sec |
|--------|------|------|-----|-----|
| baseline_hybrid | 23/40 | 29/40 | 0.6542 | 30.7 |
| hybrid_title_emb | 29/40 | 33/40 | 0.8187 | 110.9 |
| hybrid_auto_lexicon | 5/40 | 18/40 | 0.2842 | 70.7 |
| hybrid_no_manual | 22/40 | 29/40 | 0.6417 | 20.1 |
| hybrid_title_auto | 10/40 | 19/40 | 0.426 | 163.6 |
| rerank20 | 24/40 | 32/40 | 0.7317 | 307.3 |
| rerank40 | 24/40 | 32/40 | 0.7317 | 279.1 |
| title_emb_rerank20 | 22/40 | 32/40 | 0.7083 | 387.2 |

세트 역할: eval/H/N/M/P/Q/R — 모두 **개발용 표기**. R은 튜닝 금지.
Workers AI rerank: VM에 Cloudflare 시크릿 없음 → B 단계에서 @cf/baai/bge-reranker-base 비교 예정.
④ parent context 임베딩: 재색인 필요 → 이번 라운드 미적용( rerank passage 헤더만).