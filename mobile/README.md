# KOOS Mobile (Expo + React Native + TypeScript)

KOOS mobile app for workout tracking with Supabase Auth and Postgres. Offline-first caching stores recent workouts and sessions locally and syncs when online.

## Features

- Email login/signup (Supabase Auth)
- Screens: Login/Signup, Home, Workout Library, Create Session, Session Detail, History, Profile
- Data model: users, workouts, sessions, sets, PRs
- Offline-first cache for workouts/sessions and a pending sync queue
- Basic validation and weekly volume + PR metrics

## Setup

1. Install dependencies:

```bash
cd /Users/bartwingelaar/KOOS/koos-app/mobile
npm install
```

2. Create env file:

```bash
cp .env.example .env
```

3. Set env vars in `.env`:

```
EXPO_PUBLIC_SUPABASE_URL=
EXPO_PUBLIC_SUPABASE_ANON_KEY=
```

4. Start Expo:

```bash
npm run start
```

## Supabase Migrations (CLI)

From the repo root:

```bash
cd /Users/bartwingelaar/KOOS/koos-app
supabase init
supabase start
supabase db reset
```

This applies the SQL in `supabase/migrations/`.

## Local Dev Configuration

After `supabase start`, copy the local URL and anon key into `/Users/bartwingelaar/KOOS/koos-app/mobile/.env`:

```
EXPO_PUBLIC_SUPABASE_URL=http://localhost:54321
EXPO_PUBLIC_SUPABASE_ANON_KEY=your-local-anon-key
```

## Scripts

- `npm run start` - start Expo dev server
- `npm run ios` - run on iOS simulator
- `npm run android` - run on Android emulator
- `npm run web` - run on web
- `npm run lint` - lint code

## Supabase Schema (SQL)

```sql
create table if not exists workouts (
  id text primary key,
  user_id uuid references auth.users(id) on delete cascade,
  name text not null,
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);

create table if not exists sessions (
  id text primary key,
  user_id uuid references auth.users(id) on delete cascade,
  workout_id text references workouts(id) on delete set null,
  started_at timestamptz not null,
  ended_at timestamptz,
  notes text,
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);

create table if not exists sets (
  id text primary key,
  user_id uuid references auth.users(id) on delete cascade,
  session_id text not null,
  exercise text not null,
  reps integer not null,
  weight numeric not null,
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);

create table if not exists prs (
  id text primary key,
  user_id uuid references auth.users(id) on delete cascade,
  exercise text not null,
  weight numeric not null,
  reps integer not null,
  achieved_at timestamptz default now(),
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);
```

## Offline Sync Notes

- Workouts and sessions are cached locally via AsyncStorage.
- Create actions are queued and synced to Supabase when network is available.
- Use Profile screen to trigger manual sync.

## Project Structure

- `App.tsx` - app entry
- `src/components` - reusable UI components
- `src/navigation` - navigation stacks and tabs
- `src/screens` - screen implementations
- `src/services` - Supabase, cache, sync, validation
- `src/utils` - date and metrics helpers
