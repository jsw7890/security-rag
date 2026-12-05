-- 질문 횟수 제한 (IP는 Worker에서 해시한 값만 저장, 오래된 행은 호출 시 삭제)
create table if not exists rag.usage_daily (ip text not null, usage_day date not null, query_count int not null default 0, primary key (ip, usage_day));
create table if not exists rag.usage_minute (ip text not null, minute_bucket timestamptz not null, query_count int not null default 0, primary key (ip, minute_bucket));
alter table rag.usage_daily enable row level security;
alter table rag.usage_minute enable row level security;
revoke all on rag.usage_daily, rag.usage_minute from public, anon, authenticated;
grant select, insert, update, delete on rag.usage_daily, rag.usage_minute to service_role;

create or replace function rag.check_and_inc_rate(p_ip text, p_daily_limit int default 40, p_per_minute_limit int default 10)
returns boolean
language plpgsql
security definer
set search_path to 'rag'
as $$
declare
  d date := (timezone('utc', now()))::date;
  m timestamptz := date_trunc('minute', timezone('utc', now()));
  daily int;
  minute int;
begin
  delete from rag.usage_daily where usage_day < d - 1;
  delete from rag.usage_minute where minute_bucket < m - interval '1 hour';
  insert into rag.usage_daily (ip, usage_day, query_count) values (p_ip, d, 0) on conflict (ip, usage_day) do nothing;
  insert into rag.usage_minute (ip, minute_bucket, query_count) values (p_ip, m, 0) on conflict (ip, minute_bucket) do nothing;
  select query_count into daily from rag.usage_daily where ip = p_ip and usage_day = d for update;
  select query_count into minute from rag.usage_minute where ip = p_ip and minute_bucket = m for update;
  if daily >= p_daily_limit or minute >= p_per_minute_limit then
    return false;
  end if;
  update rag.usage_daily set query_count = query_count + 1 where ip = p_ip and usage_day = d;
  update rag.usage_minute set query_count = query_count + 1 where ip = p_ip and minute_bucket = m;
  return true;
end;
$$;
revoke all on function rag.check_and_inc_rate(text, int, int) from public, anon, authenticated;
grant execute on function rag.check_and_inc_rate(text, int, int) to service_role;
delete from rag.usage_daily; delete from rag.usage_minute;
