-- security-rag 전용 스키마 (공개 public 스키마 사용 금지)
create extension if not exists vector;

create schema if not exists rag;

create table if not exists rag.chunks (
  chunk_id text primary key,
  doc_no text not null,
  doc_type text,
  title text,
  article_no text,
  article_heading text,
  section_path text,
  item_code text,
  page_label text,
  page_number int,
  domain text[] default '{}',
  source_priority text,
  finance boolean default false,
  search_text text not null,
  body_text text not null,
  embedding vector(1024) not null,
  title_embedding vector(1024),
  fts tsvector generated always as (
    to_tsvector('simple', coalesce(search_text, ''))
  ) stored,
  inserted_at timestamptz default now()
);

create index if not exists chunks_embedding_idx
  on rag.chunks using ivfflat (embedding vector_cosine_ops) with (lists = 100);

create index if not exists chunks_fts_idx on rag.chunks using gin (fts);
create index if not exists chunks_doc_no_idx on rag.chunks (doc_no);

alter table rag.chunks enable row level security;
-- 공개 정책 없음: service_role API 경로만 사용 (Worker 비밀 키)

create or replace function rag.hybrid_search(
  query_text text,
  query_embedding vector(1024),
  match_count int default 30,
  include_finance boolean default false
)
returns table (
  chunk_id text,
  doc_no text,
  title text,
  article_no text,
  item_code text,
  page_number int,
  page_label text,
  body_text text,
  vec_rank int,
  fts_rank int,
  title_sim double precision,
  rrf_score double precision
)
language sql
stable
as $$
  with filtered as (
    select c.*
    from rag.chunks c
    where include_finance or not c.finance
  ),
  vec as (
    select f.chunk_id,
      row_number() over (order by f.embedding <=> query_embedding) as rnk
    from filtered f
    order by f.embedding <=> query_embedding
    limit greatest(match_count, 40)
  ),
  fts as (
    select f.chunk_id,
      row_number() over (
        order by ts_rank_cd(f.fts, websearch_to_tsquery('simple', query_text)) desc
      ) as rnk
    from filtered f
    where f.fts @@ websearch_to_tsquery('simple', query_text)
    limit greatest(match_count, 40)
  ),
  title as (
    select f.chunk_id,
      row_number() over (
        order by (1 - (f.title_embedding <=> query_embedding)) desc nulls last
      ) as rnk,
      greatest(0::float, 1 - (f.title_embedding <=> query_embedding)) as title_sim
    from filtered f
    where f.title_embedding is not null
    order by f.title_embedding <=> query_embedding
    limit 48
  ),
  merged as (
    select
      coalesce(v.chunk_id, f.chunk_id, t.chunk_id) as chunk_id,
      v.rnk as vec_rank,
      f.rnk as fts_rank,
      t.rnk as title_rank,
      coalesce(t.title_sim, 0) as title_sim
    from vec v
    full outer join fts f on f.chunk_id = v.chunk_id
    full outer join title t on t.chunk_id = coalesce(v.chunk_id, f.chunk_id)
  ),
  scored as (
    select
      m.chunk_id,
      m.vec_rank,
      m.fts_rank,
      m.title_sim,
      (
        coalesce(1.0 / (60 + m.vec_rank), 0)
        + coalesce(1.0 / (60 + m.fts_rank), 0)
        + coalesce(1.0 / (60 + m.title_rank), 0) * case when m.title_sim > 0 then 1.2 else 0 end
      ) as rrf_score
    from merged m
  )
  select
    c.chunk_id,
    c.doc_no,
    c.title,
    c.article_no,
    c.item_code,
    c.page_number,
    c.page_label,
    c.body_text,
    s.vec_rank::int,
    s.fts_rank::int,
    s.title_sim,
    s.rrf_score
  from scored s
  join rag.chunks c on c.chunk_id = s.chunk_id
  order by s.rrf_score desc, c.chunk_id
  limit match_count;
$$;

revoke all on schema rag from public, anon, authenticated;
grant usage on schema rag to service_role;
grant select on all tables in schema rag to service_role;
grant execute on all functions in schema rag to service_role;