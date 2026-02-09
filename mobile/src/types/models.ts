export type Workout = {
  id: string;
  user_id: string;
  name: string;
  created_at: string;
  updated_at?: string | null;
};

export type Session = {
  id: string;
  user_id: string;
  workout_id: string;
  started_at: string;
  ended_at?: string | null;
  notes?: string | null;
  local_only?: boolean;
};

export type SetEntry = {
  id: string;
  session_id: string;
  exercise: string;
  reps: number;
  weight: number;
  created_at: string;
};

export type PR = {
  id: string;
  user_id: string;
  exercise: string;
  weight: number;
  reps: number;
  achieved_at: string;
};

export type SessionWithSets = {
  session: Session;
  sets: SetEntry[];
};

export type PendingOp = {
  id: string;
  type: "create_session" | "create_workout";
  payload: unknown;
  created_at: string;
};
