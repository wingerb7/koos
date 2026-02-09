import React, { useEffect, useMemo, useState } from "react";
import { Alert, StyleSheet, Text, View } from "react-native";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { Input } from "@/components/Input";
import { ListEmpty } from "@/components/ListEmpty";
import { Screen } from "@/components/Screen";
import { useAuth } from "@/services/auth-provider";
import { getCachedSessions, setCachedSessions } from "@/services/cache";
import { loadWorkouts } from "@/services/data";
import { createLocalId, queueCreateSession } from "@/services/sync";
import { validatePositiveNumber, validateRequired } from "@/services/validation";
import { SessionWithSets, SetEntry, Workout } from "@/types/models";

export default function CreateSessionScreen() {
  const { user } = useAuth();
  const [workouts, setWorkouts] = useState<Workout[]>([]);
  const [selectedWorkoutId, setSelectedWorkoutId] = useState<string | null>(null);
  const [exercise, setExercise] = useState("");
  const [reps, setReps] = useState("");
  const [weight, setWeight] = useState("");
  const [sets, setSets] = useState<SetEntry[]>([]);

  useEffect(() => {
    if (!user) return;
    loadWorkouts(user.id)
      .then(setWorkouts)
      .catch((error) => {
        Alert.alert("Session expired", String((error as Error).message ?? "Please sign in again."));
      });
  }, [user]);

  const selectedWorkout = useMemo(
    () => workouts.find((w) => w.id === selectedWorkoutId) ?? null,
    [selectedWorkoutId, workouts]
  );

  const addSet = () => {
    const exerciseError = validateRequired(exercise, "Exercise");
    const repsNumber = Number(reps);
    const weightNumber = Number(weight);
    const repsError = validatePositiveNumber(repsNumber, "Reps");
    const weightError = validatePositiveNumber(weightNumber, "Weight");

    if (exerciseError || repsError || weightError) {
      Alert.alert("Invalid set", exerciseError || repsError || weightError || "Check inputs");
      return;
    }

    const entry: SetEntry = {
      id: createLocalId("set"),
      session_id: "pending",
      exercise: exercise.trim(),
      reps: repsNumber,
      weight: weightNumber,
      created_at: new Date().toISOString(),
    };

    setSets((prev) => [entry, ...prev]);
    setExercise("");
    setReps("");
    setWeight("");
  };

  const saveSession = async () => {
    if (!user) return;
    if (!selectedWorkout) {
      Alert.alert("Select a workout", "Choose a workout before saving.");
      return;
    }
    if (sets.length === 0) {
      Alert.alert("Add sets", "Log at least one set.");
      return;
    }

    const sessionId = createLocalId("session");
    const startedAt = new Date().toISOString();

    const sessionWithSets: SessionWithSets = {
      session: {
        id: sessionId,
        user_id: user.id,
        workout_id: selectedWorkout.id,
        started_at: startedAt,
        ended_at: startedAt,
        notes: null,
        local_only: true,
      },
      sets: sets.map((set) => ({ ...set, session_id: sessionId })),
    };

    const cached = await getCachedSessions();
    const next = [sessionWithSets, ...cached];
    await setCachedSessions(next);
    await queueCreateSession(sessionWithSets);

    setSets([]);
    Alert.alert("Session saved", "It will sync when you are online.");
  };

  return (
    <Screen>
      <Text style={styles.title}>Create session</Text>

      <Card>
        <Text style={styles.sectionTitle}>Select workout</Text>
        {workouts.length === 0 ? (
          <ListEmpty message="Create a workout first." />
        ) : (
          workouts.map((workout) => (
            <Button
              key={workout.id}
              label={workout.name}
              onPress={() => setSelectedWorkoutId(workout.id)}
              variant={selectedWorkoutId === workout.id ? "primary" : "secondary"}
            />
          ))
        )}
      </Card>

      <Card>
        <Text style={styles.sectionTitle}>Add set</Text>
        <Input label="Exercise" value={exercise} onChangeText={setExercise} />
        <Input label="Reps" value={reps} onChangeText={setReps} keyboardType="numeric" />
        <Input label="Weight (kg)" value={weight} onChangeText={setWeight} keyboardType="numeric" />
        <Button label="Add set" onPress={addSet} />
      </Card>

      <Card>
        <Text style={styles.sectionTitle}>Sets</Text>
        {sets.length === 0 ? (
          <ListEmpty message="No sets yet." />
        ) : (
          sets.map((set) => (
            <View key={set.id} style={styles.setRow}>
              <Text style={styles.setName}>{set.exercise}</Text>
              <Text style={styles.setDetail}>{set.reps} reps @ {set.weight} kg</Text>
            </View>
          ))
        )}
        <Button label="Save session" onPress={saveSession} />
      </Card>

      {selectedWorkout ? (
        <Text style={styles.selectedNote}>Selected workout: {selectedWorkout.name}</Text>
      ) : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  title: {
    fontSize: 24,
    fontWeight: "700",
    marginBottom: 12,
    color: "#0f172a",
  },
  sectionTitle: {
    fontWeight: "600",
    marginBottom: 10,
  },
  setRow: {
    marginBottom: 10,
  },
  setName: {
    fontWeight: "600",
  },
  setDetail: {
    color: "#475569",
  },
  selectedNote: {
    color: "#64748b",
    marginTop: 8,
  },
});
