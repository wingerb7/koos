import { SessionWithSets } from "@/types/models";
import { isSameWeek } from "@/utils/dates";

export function weeklyVolume(sessions: SessionWithSets[]) {
  const now = new Date();
  let volume = 0;

  sessions.forEach((entry) => {
    const started = new Date(entry.session.started_at);
    if (!isSameWeek(started, now)) return;
    entry.sets.forEach((set) => {
      volume += set.reps * set.weight;
    });
  });

  return Math.round(volume);
}

export function personalRecords(sessions: SessionWithSets[]) {
  const prByExercise: Record<string, number> = {};

  sessions.forEach((entry) => {
    entry.sets.forEach((set) => {
      const key = set.exercise.toLowerCase();
      const score = set.weight;
      if (!prByExercise[key] || score > prByExercise[key]) {
        prByExercise[key] = score;
      }
    });
  });

  return Object.entries(prByExercise)
    .map(([exercise, weight]) => ({ exercise, weight }))
    .sort((a, b) => b.weight - a.weight);
}
