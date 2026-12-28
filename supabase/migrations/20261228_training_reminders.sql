-- Training reminders (web push). A player turns them on from the Training page; their phone's
-- push subscription is kept here against the club. The training-reminders function sends the
-- session plan 4 hours before a session and a check-in nudge 1 hour after it ends, once each.

create table if not exists public.push_subscriptions (
  endpoint text primary key,
  user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  club_id uuid not null references public.clubs(id) on delete cascade,
  p256dh text not null,
  auth text not null,
  created_at timestamptz not null default now()
);
create index if not exists push_subscriptions_club on public.push_subscriptions (club_id);
alter table public.push_subscriptions enable row level security;
drop policy if exists push_subs_select on public.push_subscriptions;
create policy push_subs_select on public.push_subscriptions for select using (user_id = auth.uid());
drop policy if exists push_subs_insert on public.push_subscriptions;
create policy push_subs_insert on public.push_subscriptions for insert
  with check (user_id = auth.uid() and club_id in (select public.my_club_ids()));
drop policy if exists push_subs_update on public.push_subscriptions;
create policy push_subs_update on public.push_subscriptions for update
  using (user_id = auth.uid()) with check (user_id = auth.uid() and club_id in (select public.my_club_ids()));
drop policy if exists push_subs_delete on public.push_subscriptions;
create policy push_subs_delete on public.push_subscriptions for delete using (user_id = auth.uid());

-- The sending keys: one row, made by the function on first use. No policies, so only the
-- function (service role) can read it.
create table if not exists public.push_keys (
  id integer primary key default 1 check (id = 1),
  public_key text not null,
  keys jsonb not null,
  created_at timestamptz not null default now()
);
alter table public.push_keys enable row level security;
revoke all on public.push_keys from anon, authenticated;

alter table public.training_sessions
  add column if not exists plan_reminded_at timestamptz,
  add column if not exists checkin_reminded_at timestamptz;

-- Every 15 minutes.
create extension if not exists pg_cron;
create extension if not exists pg_net;
select cron.unschedule('training-reminders') where exists (select 1 from cron.job where jobname = 'training-reminders');
select cron.schedule('training-reminders', '*/15 * * * *',
  $$ select net.http_post(url := 'https://grwihhxbwfcwpvyqpdkr.supabase.co/functions/v1/training-reminders',
       headers := '{"Content-Type": "application/json"}'::jsonb, body := '{"run": true}'::jsonb) $$);
