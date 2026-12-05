-- 웹 검색 v2 보조 객체 (2026-12-05): 접두어 검색용 어휘 테이블과 kw_search 최종판
drop table if exists rag.lex;
create table rag.lex as
  select c.chunk_id, u.lexeme, coalesce(array_length(u.positions,1),1)::int as tf, length(c.fts)::int as dl, c.finance
  from rag.chunks c, unnest(c.fts) u;
create index lex_lexeme_idx on rag.lex (lexeme text_pattern_ops);
alter table rag.lex enable row level security;
revoke all on rag.lex from public, anon, authenticated;
grant select on rag.lex to service_role;

drop table if exists rag.lex_stats;
create table rag.lex_stats as
 select true as include_finance, count(*)::float n, avg(length(fts))::float avgdl from rag.chunks
 union all
 select false, count(*)::float, avg(length(fts))::float from rag.chunks where not finance;
alter table rag.lex_stats enable row level security;
revoke all on rag.lex_stats from public, anon, authenticated;
grant select on rag.lex_stats to service_role;

create or replace function rag.kw_search(terms text[], match_count int default 40, include_finance boolean default false)
returns table (chunk_id text, score double precision, matched int)
language sql stable
as $$
  with st as (select s.n, s.avgdl from rag.lex_stats s where s.include_finance = kw_search.include_finance),
  t as (select distinct term from unnest(terms) term where length(term) >= 1),
  m as (
    select t.term, l.chunk_id, sum(l.tf)::float tf, max(l.dl)::float dl
    from t join lateral (
      select * from rag.lex x where x.lexeme ~>=~ t.term and x.lexeme ~<~ (t.term || chr(1114111))
    ) l on true
    where kw_search.include_finance or not l.finance
    group by t.term, l.chunk_id
  ),
  d as (select term, count(*)::float df from m group by term),
  s as (
    select m.chunk_id,
      sum(ln(1 + (st.n - d.df + 0.5) / (d.df + 0.5)) * (m.tf * 2.2) / (m.tf + 1.2 * (0.25 + 0.75 * m.dl / st.avgdl))) score,
      count(*)::int matched
    from m join d using (term) cross join st
    group by m.chunk_id
  )
  select s.chunk_id, s.score, s.matched from s order by s.score desc, s.chunk_id limit match_count;
$$;
revoke all on function rag.kw_search(text[], int, boolean) from public, anon, authenticated;
grant execute on function rag.kw_search(text[], int, boolean) to service_role;
