-- URL shortener schema. Run once in Supabase → SQL Editor.
create table if not exists public.links (
  code       text primary key check (code ~ '^[A-Za-z0-9_-]{3,32}$'),
  url        text not null check (char_length(url) <= 2048),
  clicks     integer not null default 0,
  created_at timestamptz not null default now()
);

-- Only the API (using the service role key on the server) touches this table.
-- RLS on with no policies = no access through the public anon key.
alter table public.links enable row level security;

-- Atomic click counter, called on every redirect.
create or replace function public.increment_clicks(p_code text)
returns integer
language sql
security definer
set search_path = public
as $$
  update public.links set clicks = clicks + 1 where code = p_code returning clicks;
$$;

revoke execute on function public.increment_clicks(text) from public, anon, authenticated;
