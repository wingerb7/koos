import AsyncStorage from "@react-native-async-storage/async-storage";
import { PendingOp, SessionWithSets, Workout } from "@/types/models";

const KEYS = {
  workouts: "koos.cache.workouts",
  sessions: "koos.cache.sessions",
  pending: "koos.cache.pending",
};

async function getJson<T>(key: string, fallback: T): Promise<T> {
  const raw = await AsyncStorage.getItem(key);
  if (!raw) return fallback;
  try {
    return JSON.parse(raw) as T;
  } catch {
    return fallback;
  }
}

async function setJson<T>(key: string, value: T) {
  await AsyncStorage.setItem(key, JSON.stringify(value));
}

export async function getCachedWorkouts(): Promise<Workout[]> {
  return getJson<Workout[]>(KEYS.workouts, []);
}

export async function setCachedWorkouts(workouts: Workout[]) {
  await setJson(KEYS.workouts, workouts);
}

export async function getCachedSessions(): Promise<SessionWithSets[]> {
  return getJson<SessionWithSets[]>(KEYS.sessions, []);
}

export async function setCachedSessions(sessions: SessionWithSets[]) {
  await setJson(KEYS.sessions, sessions);
}

export async function getPendingOps(): Promise<PendingOp[]> {
  return getJson<PendingOp[]>(KEYS.pending, []);
}

export async function setPendingOps(ops: PendingOp[]) {
  await setJson(KEYS.pending, ops);
}

export async function addPendingOp(op: PendingOp) {
  const ops = await getPendingOps();
  ops.unshift(op);
  await setPendingOps(ops);
}
