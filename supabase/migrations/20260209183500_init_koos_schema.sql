-- KOOS schema: workouts, sessions, sets, prs

create extension if not exists "pgcrypto";

-- Helper functions
create or replace function public.set_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

create or replace function public.set_user_id()
returns trigger
language plpgsql
as $$
begin
  if new.user_id is null then
    new.user_id = auth.uid();
  end if;
  return new;
end;
$$;

-- Tables
create table if not exists public.workouts (
  id text primary key,
  user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  name text not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.sessions (
  id text primary key,
  user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  workout_id text references public.workouts(id) on delete set null,
  started_at timestamptz not null,
  ended_at timestamptz,
  notes text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.sets (
  id text primary key,
  user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  session_id text not null,
  exercise text not null,
  reps integer not null,
  weight numeric not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint sets_session_fk foreign key (session_id, user_id)
    references public.sessions(id, user_id) on delete cascade
);

create table if not exists public.prs (
  id text primary key,
  user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  exercise text not null,
  weight numeric not null,
  reps integer not null,
  achieved_at timestamptz not null default now(),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- Indexes
create index if not exists workouts_user_id_idx on public.workouts(user_id);
create index if not exists sessions_user_id_idx on public.sessions(user_id);
create index if not exists sessions_workout_id_idx on public.sessions(workout_id);
create unique index if not exists sessions_id_user_id_idx on public.sessions(id, user_id);
create index if not exists sets_user_id_idx on public.sets(user_id);
create index if not exists sets_session_id_idx on public.sets(session_id);
create index if not exists prs_user_id_idx on public.prs(user_id);

-- Triggers
create trigger workouts_set_user_id
before insert on public.workouts
for each row execute function public.set_user_id();

create trigger sessions_set_user_id
before insert on public.sessions
for each row execute function public.set_user_id();

create trigger sets_set_user_id
before insert on public.sets
for each row execute function public.set_user_id();

create trigger prs_set_user_id
before insert on public.prs
for each row execute function public.set_user_id();

create trigger workouts_updated_at
before update on public.workouts
for each row execute function public.set_updated_at();

create trigger sessions_updated_at
before update on public.sessions
for each row execute function public.set_updated_at();

create trigger sets_updated_at
before update on public.sets
for each row execute function public.set_updated_at();

create trigger prs_updated_at
before update on public.prs
for each row execute function public.set_updated_at();

-- RLS
alter table public.workouts enable row level security;
alter table public.sessions enable row level security;
alter table public.sets enable row level security;
alter table public.prs enable row level security;

-- Policies: workouts
create policy workouts_select_own on public.workouts
  for select using (user_id = auth.uid());

create policy workouts_insert_own on public.workouts
  for insert with check (user_id = auth.uid());

create policy workouts_update_own on public.workouts
  for update using (user_id = auth.uid()) with check (user_id = auth.uid());

create policy workouts_delete_own on public.workouts
  for delete using (user_id = auth.uid());

-- Policies: sessions
create policy sessions_select_own on public.sessions
  for select using (user_id = auth.uid());

create policy sessions_insert_own on public.sessions
  for insert with check (user_id = auth.uid());

create policy sessions_update_own on public.sessions
  for update using (user_id = auth.uid()) with check (user_id = auth.uid());

create policy sessions_delete_own on public.sessions
  for delete using (user_id = auth.uid());

-- Policies: sets
create policy sets_select_own on public.sets
  for select using (user_id = auth.uid());

create policy sets_insert_own on public.sets
  for insert with check (user_id = auth.uid());

create policy sets_update_own on public.sets
  for update using (user_id = auth.uid()) with check (user_id = auth.uid());

create policy sets_delete_own on public.sets
  for delete using (user_id = auth.uid());

-- Policies: prs
create policy prs_select_own on public.prs
  for select using (user_id = auth.uid());

create policy prs_insert_own on public.prs
  for insert with check (user_id = auth.uid());

create policy prs_update_own on public.prs
  for update using (user_id = auth.uid()) with check (user_id = auth.uid());

create policy prs_delete_own on public.prs
  for delete using (user_id = auth.uid());
