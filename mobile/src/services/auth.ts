import { supabase } from "@/services/supabase";

export async function getCurrentUserId() {
  const { data, error } = await supabase.auth.getUser();
  if (error || !data.user) return null;
  return data.user.id;
}

export function requireUserId(userId: string | null | undefined) {
  if (!userId) {
    throw new Error("You are not signed in. Please log in again.");
  }
  return userId;
}

export function isAuthError(error: unknown) {
  const status = (error as { status?: number })?.status;
  return status === 401 || status === 403;
}

export function authErrorMessage() {
  return "Your session expired. Please sign in again.";
}
