-- Run once in Supabase SQL Editor as project owner. Idempotent.
-- Service role only: browser clients cannot read OAuth verifiers or provider tokens.
begin;
create table if not exists public.atlas_sessions (
  id text primary key check (id ~ '^[0-9a-f]{64}$'),
  deadline double precision not null,
  data jsonb not null,
  refresh_lease double precision not null default 0
);
create table if not exists public.atlas_oauth_flows (
  id text primary key check (id ~ '^[0-9a-f]{64}$'),
  deadline double precision not null,
  data jsonb not null
);
create table if not exists public.atlas_watchlists (
  user_id uuid not null references auth.users(id) on delete cascade,
  symbol text not null check (symbol ~ '^[A-Z][A-Z0-9.\-]{0,9}$'),
  added_at timestamptz not null default clock_timestamp(),
  primary key(user_id,symbol)
);
create index if not exists atlas_sessions_deadline on public.atlas_sessions(deadline);
create index if not exists atlas_oauth_flows_deadline on public.atlas_oauth_flows(deadline);
alter table public.atlas_sessions enable row level security;
alter table public.atlas_oauth_flows enable row level security;
alter table public.atlas_watchlists enable row level security;
revoke all on public.atlas_sessions,public.atlas_oauth_flows,public.atlas_watchlists from public,anon,authenticated;
grant select,insert,update,delete on public.atlas_sessions,public.atlas_oauth_flows,public.atlas_watchlists to service_role;

-- Opportunistic cleanup when a new login or OAuth flow is inserted.
create or replace function public.atlas_prune_expired() returns trigger
language plpgsql security invoker set search_path = '' as $$
begin
  delete from public.atlas_sessions where deadline <= extract(epoch from clock_timestamp());
  delete from public.atlas_oauth_flows where deadline <= extract(epoch from clock_timestamp());
  return new;
end $$;
revoke all on function public.atlas_prune_expired() from public,anon,authenticated;
grant execute on function public.atlas_prune_expired() to service_role;
drop trigger if exists atlas_prune_sessions on public.atlas_sessions;
create trigger atlas_prune_sessions after insert on public.atlas_sessions for each statement execute function public.atlas_prune_expired();
drop trigger if exists atlas_prune_flows on public.atlas_oauth_flows;
create trigger atlas_prune_flows after insert on public.atlas_oauth_flows for each statement execute function public.atlas_prune_expired();

-- All mutations for one account serialize in the database, including the 200-symbol cap.
create or replace function public.atlas_watchlist_change(p_user uuid,p_action text,p_symbols text[])
returns jsonb language plpgsql security invoker set search_path = '' as $$
declare
  existing text[]; clean text[]; added text[]; duplicates text[]; combined text[];
begin
  if p_user is null or p_action not in ('list','add','remove') then
    return jsonb_build_object('error','Invalid watchlist request.');
  end if;
  perform pg_advisory_xact_lock(hashtextextended(p_user::text, 0));
  select coalesce(array_agg(symbol order by added_at,symbol),array[]::text[]) into existing from public.atlas_watchlists where user_id=p_user;
  select coalesce(array_agg(distinct s),array[]::text[]) into clean from unnest(coalesce(p_symbols,array[]::text[])) s;
  if cardinality(clean)>500 or exists(select 1 from unnest(clean) s where s is null or s !~ '^[A-Z][A-Z0-9.\-]{0,9}$') then
    return jsonb_build_object('error','Invalid symbols.');
  end if;
  if p_action='add' then
    select coalesce(array_agg(s),array[]::text[]) into added from unnest(clean) s where not(s=any(existing));
    select coalesce(array_agg(s),array[]::text[]) into duplicates from unnest(clean) s where s=any(existing);
    if cardinality(existing)+cardinality(added)>200 then return jsonb_build_object('error','Watchlist limit is 200 unique tickers.'); end if;
    insert into public.atlas_watchlists(user_id,symbol) select p_user,s from unnest(added) s on conflict do nothing;
  elsif p_action='remove' then
    delete from public.atlas_watchlists where user_id=p_user and symbol=any(clean);
  end if;
  select coalesce(array_agg(symbol order by added_at,symbol),array[]::text[]) into combined from public.atlas_watchlists where user_id=p_user;
  if p_action='add' then return jsonb_build_object('symbols',combined,'added',added,'duplicates',duplicates); end if;
  return jsonb_build_object('symbols',combined);
end $$;
revoke all on function public.atlas_watchlist_change(uuid,text,text[]) from public,anon,authenticated;
grant execute on function public.atlas_watchlist_change(uuid,text,text[]) to service_role;
commit;
