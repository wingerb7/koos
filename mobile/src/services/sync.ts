import NetInfo from "@react-native-community/netinfo";
import { supabase } from "@/services/supabase";
import { authErrorMessage, isAuthError } from "@/services/auth";
import { addPendingOp, getPendingOps, setPendingOps } from "@/services/cache";
import { PendingOp, SessionWithSets, Workout } from "@/types/models";

export async function isOnline() {
  const state = await NetInfo.fetch();
  return Boolean(state.isConnected && state.isInternetReachable !== false);
}

function generateId(prefix: string) {
  return `${prefix}-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

export async function queueCreateWorkout(workout: Workout) {
  const op: PendingOp = {
    id: generateId("op"),
    type: "create_workout",
    payload: workout,
    created_at: new Date().toISOString(),
  };
  await addPendingOp(op);
}

export async function queueCreateSession(sessionWithSets: SessionWithSets) {
  const op: PendingOp = {
    id: generateId("op"),
    type: "create_session",
    payload: sessionWithSets,
    created_at: new Date().toISOString(),
  };
  await addPendingOp(op);
}

export async function syncPendingOps() {
  const online = await isOnline();
  if (!online) return { synced: 0, pending: 0, authError: null as string | null };

  const ops = await getPendingOps();
  if (ops.length === 0) return { synced: 0, pending: 0, authError: null as string | null };

  const remaining: PendingOp[] = [];
  let synced = 0;

  let authError: string | null = null;

  for (const op of ops) {
    try {
      if (op.type === "create_workout") {
        const workout = op.payload as Workout;
        const { error } = await supabase
          .from("workouts")
          .upsert(
            {
              id: workout.id,
              user_id: workout.user_id,
              name: workout.name,
              created_at: workout.created_at,
              updated_at: workout.updated_at ?? null,
            },
            { onConflict: "id" }
          );
        if (error) throw error;
      }

      if (op.type === "create_session") {
        const payload = op.payload as SessionWithSets;
        const { session, sets } = payload;

        const { error: sessionError } = await supabase
          .from("sessions")
          .upsert(
            {
              id: session.id,
              user_id: session.user_id,
              workout_id: session.workout_id,
              started_at: session.started_at,
              ended_at: session.ended_at ?? null,
              notes: session.notes ?? null,
            },
            { onConflict: "id" }
          );
        if (sessionError) throw sessionError;

        if (sets.length > 0) {
          const { error: setsError } = await supabase.from("sets").upsert(
            sets.map((set) => ({
              id: set.id,
              session_id: set.session_id,
              exercise: set.exercise,
              reps: set.reps,
              weight: set.weight,
              created_at: set.created_at,
            })),
            { onConflict: "id" }
          );
          if (setsError) throw setsError;
        }
      }

      synced += 1;
    } catch (error) {
      if (error && isAuthError(error)) {
        authError = authErrorMessage();
      }
      remaining.push(op);
    }
  }

  await setPendingOps(remaining);
  return { synced, pending: remaining.length, authError };
}

export function createLocalId(prefix: string) {
  return generateId(prefix);
}
