-- 웹 검색 v2 (2026-12-05): 정확 벡터 검색 + 접두어 키워드 BM25 근사 + 청크 조회
-- 모두 rag 스키마, service_role만 실행 가능 (RLS 유지, 공개 정책 없음)

-- 1) 벡터 검색: 5,721행이라 ivfflat 근사 대신 전수 비교(정확도 우선)
create or replace function rag.vec_search(
  query_embedding vector(1024),
  match_count int default 40,
  include_finance boolean default false
)
returns table (chunk_id text, sim double precision)
language sql
stable
set enable_indexscan = off
as $$
  select c.chunk_id, 1 - (c.embedding <=> query_embedding) as sim
  from rag.chunks c
  where include_finance or not c.finance
  order by c.embedding <=> query_embedding
  limit match_count;
$$;

-- 2) 키워드 검색: 질문 단어(조사 제거)를 접두어로 찾고, 단어별 희소도(IDF)와 빈도로 점수화 (BM25 근사)
create or replace function rag.kw_search(
  terms text[],
  match_count int default 40,
  include_finance boolean default false
)
returns table (chunk_id text, score double precision, matched int)
language plpgsql
stable
as $$
declare
  n_docs int;
  avg_len double precision;
begin
  select count(*), avg(length(c.fts)) into n_docs, avg_len
  from rag.chunks c where include_finance or not c.finance;

  return query
  with t as (
    select distinct term,
      to_tsquery('simple', quote_literal(term) || ':*') as q
    from unnest(terms) as term
    where length(term) >= 1
  ),
  d as (
    select t.term, t.q,
      (select count(*) from rag.chunks c
        where c.fts @@ t.q and (include_finance or not c.finance)) as df
    from t
  ),
  s as (
    select c.chunk_id,
      sum(
        ln(1 + (n_docs - d.df + 0.5) / (d.df + 0.5))
        * (greatest(ts_rank(c.fts, d.q, 0) / 0.0607927, 1.0) * 2.2)
        / (greatest(ts_rank(c.fts, d.q, 0) / 0.0607927, 1.0)
           + 1.2 * (0.25 + 0.75 * length(c.fts) / avg_len))
      ) as score,
      count(*)::int as matched
    from d
    join rag.chunks c on c.fts @@ d.q
    where d.df > 0 and (include_finance or not c.finance)
    group by c.chunk_id
  )
  select s.chunk_id, s.score, s.matched from s
  order by s.score desc, s.chunk_id
  limit match_count;
end;
$$;

-- 3) 청크 상세 조회 (화면 표시·LLM 근거용)
create or replace function rag.get_chunks(ids text[])
returns table (
  chunk_id text, doc_no text, doc_type text, title text, article_no text,
  article_heading text, section_path text, item_code text, page_label text,
  page_number int, source_priority text, body_text text
)
language sql
stable
as $$
  select c.chunk_id, c.doc_no, c.doc_type, c.title, c.article_no, c.article_heading,
         c.section_path, c.item_code, c.page_label, c.page_number, c.source_priority, c.body_text
  from rag.chunks c
  where c.chunk_id = any(ids);
$$;

-- 4) 문서 목록 (화면의 '검색 대상 문서' 표시용)
create or replace function rag.doc_list()
returns table (doc_no text, title text, doc_type text, source_priority text, chunks bigint, finance boolean)
language sql
stable
as $$
  select c.doc_no, min(c.title), min(c.doc_type), min(c.source_priority), count(*), bool_or(c.finance)
  from rag.chunks c group by c.doc_no order by c.doc_no;
$$;

revoke all on function rag.vec_search(vector, int, boolean) from public, anon, authenticated;
revoke all on function rag.kw_search(text[], int, boolean) from public, anon, authenticated;
revoke all on function rag.get_chunks(text[]) from public, anon, authenticated;
revoke all on function rag.doc_list() from public, anon, authenticated;
grant execute on function rag.vec_search(vector, int, boolean) to service_role;
grant execute on function rag.kw_search(text[], int, boolean) to service_role;
grant execute on function rag.get_chunks(text[]) to service_role;
grant execute on function rag.doc_list() to service_role;
grant execute on function rag.check_and_inc_rate(text, int, int) to service_role;
