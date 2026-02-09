import { supabase } from "@/services/supabase";
import {
  getCachedSessions,
  getCachedWorkouts,
  setCachedSessions,
  setCachedWorkouts,
} from "@/services/cache";
import { authErrorMessage, isAuthError, requireUserId } from "@/services/auth";
import { isOnline } from "@/services/sync";
import { SessionWithSets, Workout } from "@/types/models";

export async function loadWorkouts(userId: string) {
  const uid = requireUserId(userId);
  const cached = await getCachedWorkouts();
  const online = await isOnline();

  if (!online) return cached;

  const { data, error } = await supabase
    .from("workouts")
    .select("*")
    .eq("user_id", uid)
    .order("created_at", { ascending: false });

  if (error) {
    if (isAuthError(error)) throw new Error(authErrorMessage());
    return cached;
  }

  const workouts = (data ?? []) as Workout[];
  await setCachedWorkouts(workouts);
  return workouts;
}

export async function loadSessions(userId: string) {
  const uid = requireUserId(userId);
  const cached = await getCachedSessions();
  const online = await isOnline();

  if (!online) return cached;

  const { data: sessionsData, error } = await supabase
    .from("sessions")
    .select("*")
    .eq("user_id", uid)
    .order("started_at", { ascending: false });

  if (error || !sessionsData) {
    if (error && isAuthError(error)) throw new Error(authErrorMessage());
    return cached;
  }

  const sessionIds = sessionsData.map((s) => s.id);
  let setsBySession: Record<string, any[]> = {};

  if (sessionIds.length > 0) {
    const { data: setsData } = await supabase
      .from("sets")
      .select("*")
      .in("session_id", sessionIds);

    setsBySession = (setsData ?? []).reduce<Record<string, any[]>>((acc, set) => {
      acc[set.session_id] = acc[set.session_id] || [];
      acc[set.session_id].push(set);
      return acc;
    }, {});
  }

  const sessions: SessionWithSets[] = sessionsData.map((session) => ({
    session,
    sets: setsBySession[session.id] ?? [],
  }));

  await setCachedSessions(sessions);
  return sessions;
}
