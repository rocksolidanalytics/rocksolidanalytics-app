-- Management join codes: a second code per team that joins as an analyst instead of a player.
-- Kept in their own table with no policies, so players (who can read the clubs row) never see
-- them; only join_club reads them. Each code can expire. profiles.joined_via records which
-- kind of code an account joined with.

create table if not exists public.club_mgmt_codes (
  code text primary key,
  club_id uuid not null references public.clubs(id) on delete cascade,
  valid_until date,
  created_at timestamptz not null default now()
);
alter table public.club_mgmt_codes enable row level security;

alter table public.profiles add column if not exists joined_via text;

create or replace function public.join_club(code text)
returns json
language plpgsql
security definer
set search_path to 'public'
as $function$
declare c record; demo_id uuid := 'dddddddd-0000-4000-a000-000000000001'; mc record; mgmt boolean := false; k text := upper(trim(join_club.code));
begin
  -- The parameter is named code, like club_mgmt_codes.code, so it is read once into k and every column is qualified.
  select cl.id, cl.name, cl.join_code into c from clubs cl where upper(cl.join_code) = k limit 1;
  if c.id is null then
    select m.club_id, m.valid_until into mc from club_mgmt_codes m where upper(m.code) = k limit 1;
    if mc.club_id is not null then
      if mc.valid_until is not null and current_date > mc.valid_until then
        return json_build_object('error', 'That management code has expired. Ask the club for a new one.');
      end if;
      select cl.id, cl.name, cl.join_code into c from clubs cl where cl.id = mc.club_id;
      mgmt := true;
    end if;
  end if;
  if c.id is null then
    return json_build_object('error', 'Invalid club code');
  end if;
  if exists (select 1 from profiles where id = auth.uid() and club_id is not null and club_id <> c.id) then
    return json_build_object('error', 'This account already belongs to another club');
  end if;
  if c.id = demo_id then
    -- demo club: grant analyst so visitors can explore the whole app
    update profiles set club_id = c.id, role = 'analyst' where id = auth.uid();
  elsif mgmt then
    -- management code: analyst, unless already the club owner
    update profiles set club_id = c.id,
      role = case when role = 'owner' and club_id = c.id then 'owner' else 'analyst' end,
      joined_via = 'management code'
    where id = auth.uid();
  else
    -- player code: join as player (unless already the club analyst or owner)
    update profiles set club_id = c.id,
      role = case when role in ('analyst', 'owner') and club_id = c.id then role else 'player' end,
      joined_via = coalesce(joined_via, 'player code')
    where id = auth.uid();
  end if;
  return json_build_object('club_id', c.id, 'name', c.name,
    'role', (select role from profiles where id = auth.uid()));
end $function$;

-- Codes themselves are added directly in the database, never in this file: the repository is public.
