-- Training: session plans players can read before training, a check-in afterwards (trained,
-- held back by a knock, came but could not train, or missed and why), and session feedback.
-- Switched on per team with clubs.training.
--
-- Who sees what:
--   Players see the sessions of their club (the plan only when management share it), their
--   own check-ins and their own feedback. They never see another player's entries.
--   Management (owner and analysts, can_edit_club) plan sessions, see every check-in and
--   correct them, and read feedback through training_admin, which leaves out the name
--   of anyone who sent feedback without it.
--   A player login is tied to a squad name in player_logins, picked by the player once and
--   changeable by management.

alter table public.clubs add column if not exists training boolean not null default false;

create table if not exists public.player_logins (
  user_id uuid primary key references auth.users(id) on delete cascade,
  club_id uuid not null references public.clubs(id) on delete cascade,
  player_id uuid references public.players(id) on delete set null,
  created_at timestamptz not null default now(),
  unique (club_id, player_id)
);

create table if not exists public.training_sessions (
  id uuid primary key default gen_random_uuid(),
  club_id uuid not null references public.clubs(id) on delete cascade,
  starts_at timestamptz not null,
  minutes integer not null default 80 check (minutes between 10 and 300),
  venue text,
  focus text,
  focus_note text,
  plan jsonb not null default '[]'::jsonb,
  show_plan boolean not null default true,
  cancelled boolean not null default false,
  created_by uuid default auth.uid(),
  created_at timestamptz not null default now()
);
create index if not exists training_sessions_club_time on public.training_sessions (club_id, starts_at);

create table if not exists public.training_checkins (
  id uuid primary key default gen_random_uuid(),
  session_id uuid not null references public.training_sessions(id) on delete cascade,
  club_id uuid not null references public.clubs(id) on delete cascade,
  user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  status text not null check (status in ('full', 'limited', 'injured', 'missed')),
  reason text,
  area text,
  side text,
  note text,
  cleared_at timestamptz,
  updated_by uuid default auth.uid(),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (session_id, user_id)
);
create index if not exists training_checkins_club on public.training_checkins (club_id, session_id);

create table if not exists public.training_feedback (
  id uuid primary key default gen_random_uuid(),
  session_id uuid not null references public.training_sessions(id) on delete cascade,
  club_id uuid not null references public.clubs(id) on delete cascade,
  user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  rating integer not null check (rating between 1 and 5),
  comment text,
  anon boolean not null default true,
  created_at timestamptz not null default now(),
  unique (session_id, user_id)
);

alter table public.player_logins enable row level security;
alter table public.training_sessions enable row level security;
alter table public.training_checkins enable row level security;
alter table public.training_feedback enable row level security;

-- A session belongs to the club given.
create or replace function public.training_session_in(p_session uuid, p_club uuid)
returns boolean language sql stable security definer set search_path to 'public'
as $function$ select exists (select 1 from training_sessions where id = p_session and club_id = p_club); $function$;
grant execute on function public.training_session_in(uuid, uuid) to authenticated;

-- player_logins: a player links their own login to one squad name; management can see and change all.
drop policy if exists "player_logins read" on public.player_logins;
drop policy if exists "player_logins insert" on public.player_logins;
drop policy if exists "player_logins update" on public.player_logins;
drop policy if exists "player_logins delete" on public.player_logins;
create policy "player_logins read" on public.player_logins for select
  using (user_id = auth.uid() or public.can_edit_club(club_id));
create policy "player_logins insert" on public.player_logins for insert
  with check (club_id in (select public.my_club_ids())
    and (user_id = auth.uid() or public.can_edit_club(club_id))
    and (player_id is null or exists (select 1 from players p where p.id = player_id and p.club_id = player_logins.club_id)));
create policy "player_logins update" on public.player_logins for update
  using (user_id = auth.uid() or public.can_edit_club(club_id))
  with check (club_id in (select public.my_club_ids())
    and (player_id is null or exists (select 1 from players p where p.id = player_id and p.club_id = player_logins.club_id)));
create policy "player_logins delete" on public.player_logins for delete
  using (public.can_edit_club(club_id));

-- training_sessions: management only for direct reads and writes; players read through training_me.
drop policy if exists "training_sessions read" on public.training_sessions;
drop policy if exists "training_sessions insert" on public.training_sessions;
drop policy if exists "training_sessions update" on public.training_sessions;
drop policy if exists "training_sessions delete" on public.training_sessions;
create policy "training_sessions read" on public.training_sessions for select using (public.can_edit_club(club_id));
create policy "training_sessions insert" on public.training_sessions for insert with check (public.can_edit_club(club_id));
create policy "training_sessions update" on public.training_sessions for update using (public.can_edit_club(club_id)) with check (public.can_edit_club(club_id));
create policy "training_sessions delete" on public.training_sessions for delete using (public.can_edit_club(club_id));

-- training_checkins: a player writes and reads their own; management read and correct all.
drop policy if exists "training_checkins read" on public.training_checkins;
drop policy if exists "training_checkins insert" on public.training_checkins;
drop policy if exists "training_checkins update" on public.training_checkins;
drop policy if exists "training_checkins delete" on public.training_checkins;
create policy "training_checkins read" on public.training_checkins for select
  using (user_id = auth.uid() or public.can_edit_club(club_id));
create policy "training_checkins insert" on public.training_checkins for insert
  with check (club_id in (select public.my_club_ids()) and public.training_session_in(session_id, club_id)
    and (user_id = auth.uid() or public.can_edit_club(club_id)));
create policy "training_checkins update" on public.training_checkins for update
  using (user_id = auth.uid() or public.can_edit_club(club_id))
  with check (club_id in (select public.my_club_ids()) and public.training_session_in(session_id, club_id));
create policy "training_checkins delete" on public.training_checkins for delete
  using (public.can_edit_club(club_id));

-- training_feedback: only the player who wrote it reads it directly. Management read it
-- through training_admin, without names where the player asked for that.
drop policy if exists "training_feedback read" on public.training_feedback;
drop policy if exists "training_feedback insert" on public.training_feedback;
drop policy if exists "training_feedback update" on public.training_feedback;
create policy "training_feedback read" on public.training_feedback for select using (user_id = auth.uid());
create policy "training_feedback insert" on public.training_feedback for insert
  with check (user_id = auth.uid() and club_id in (select public.my_club_ids()) and public.training_session_in(session_id, club_id));
create policy "training_feedback update" on public.training_feedback for update
  using (user_id = auth.uid()) with check (user_id = auth.uid() and public.training_session_in(session_id, club_id));

-- What a player sees: their squad name, sessions from 21 days back to 14 days ahead (the plan
-- only when shared), and their own check-ins and feedback.
create or replace function public.training_me(p_club uuid)
returns json language sql stable security definer set search_path to 'public'
as $function$
  select case when p_club not in (select public.my_club_ids()) then null else json_build_object(
    'player', (select json_build_object('id', p.id, 'name', p.name) from player_logins l join players p on p.id = l.player_id where l.user_id = auth.uid() and l.club_id = p_club),
    'squad', coalesce((select json_agg(json_build_object('id', p.id, 'name', p.name) order by p.name) from players p where p.club_id = p_club
      and not exists (select 1 from player_logins l where l.player_id = p.id and l.user_id <> auth.uid())), '[]'::json),
    'sessions', coalesce((select json_agg(json_build_object('id', s.id, 'starts_at', s.starts_at, 'minutes', s.minutes, 'venue', s.venue, 'cancelled', s.cancelled,
        'focus', case when s.show_plan then s.focus end, 'focus_note', case when s.show_plan then s.focus_note end,
        'plan', case when s.show_plan then s.plan else '[]'::jsonb end, 'show_plan', s.show_plan) order by s.starts_at)
      from training_sessions s where s.club_id = p_club and s.starts_at > now() - interval '120 days' and s.starts_at < now() + interval '14 days'), '[]'::json),
    'checkins', coalesce((select json_agg(row_to_json(c)) from (select session_id, status, reason, area, side, note from training_checkins where club_id = p_club and user_id = auth.uid()) c), '[]'::json),
    'feedback', coalesce((select json_agg(row_to_json(f)) from (select session_id, rating, comment, anon from training_feedback where club_id = p_club and user_id = auth.uid()) f), '[]'::json))
  end;
$function$;
grant execute on function public.training_me(uuid) to authenticated;

-- What management see besides the sessions table: every login in the club with its squad
-- name, every check-in, and feedback with the name only where the player allowed it.
create or replace function public.training_admin(p_club uuid)
returns json language sql stable security definer set search_path to 'public'
as $function$
  select case when not public.can_edit_club(p_club) then null else json_build_object(
    'members', coalesce((select json_agg(json_build_object('user_id', pr.id, 'role', pr.role, 'joined', pr.created_at::date, 'last_seen', pr.last_seen,
        'player_id', l.player_id, 'name', p.name) order by p.name nulls last, pr.created_at)
      from profiles pr left join player_logins l on l.user_id = pr.id and l.club_id = p_club left join players p on p.id = l.player_id
      where pr.club_id = p_club), '[]'::json),
    'checkins', coalesce((select json_agg(row_to_json(c)) from (select id, session_id, user_id, status, reason, area, side, note, cleared_at, updated_at from training_checkins where club_id = p_club) c), '[]'::json),
    'feedback', coalesce((select json_agg(json_build_object('session_id', f.session_id, 'rating', f.rating, 'comment', f.comment,
        'name', case when f.anon then null else coalesce(p.name, 'A player') end) order by f.created_at)
      from training_feedback f left join player_logins l on l.user_id = f.user_id and l.club_id = p_club left join players p on p.id = l.player_id
      where f.club_id = p_club), '[]'::json))
  end;
$function$;
grant execute on function public.training_admin(uuid) to authenticated;

-- Teams are switched on directly in the database (clubs.training = true), not in this file.
