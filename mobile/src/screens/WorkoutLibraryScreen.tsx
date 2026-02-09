import React, { useEffect, useState } from "react";
import { Alert, StyleSheet, Text, View } from "react-native";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { Input } from "@/components/Input";
import { ListEmpty } from "@/components/ListEmpty";
import { Screen } from "@/components/Screen";
import { useAuth } from "@/services/auth-provider";
import { setCachedWorkouts } from "@/services/cache";
import { loadWorkouts } from "@/services/data";
import { createLocalId, queueCreateWorkout } from "@/services/sync";
import { validateRequired } from "@/services/validation";
import { Workout } from "@/types/models";

export default function WorkoutLibraryScreen() {
  const { user } = useAuth();
  const [workouts, setWorkouts] = useState<Workout[]>([]);
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!user) return;
    loadWorkouts(user.id)
      .then(setWorkouts)
      .catch((error) => {
        Alert.alert("Session expired", String((error as Error).message ?? "Please sign in again."));
      });
  }, [user]);

  const onCreate = async () => {
    const errorText = validateRequired(name, "Workout name");
    setError(errorText);
    if (errorText || !user) return;

    const workout: Workout = {
      id: createLocalId("workout"),
      user_id: user.id,
      name: name.trim(),
      created_at: new Date().toISOString(),
      updated_at: null,
    };

    const next = [workout, ...workouts];
    setWorkouts(next);
    await setCachedWorkouts(next);
    await queueCreateWorkout(workout);
    setName("");
    Alert.alert("Workout saved", "This workout will sync when online.");
  };

  return (
    <Screen>
      <Text style={styles.title}>Workout library</Text>
      <Card>
        <Input label="New workout" value={name} onChangeText={setName} error={error} />
        <Button label="Add workout" onPress={onCreate} />
      </Card>

      {workouts.length === 0 ? (
        <ListEmpty message="No workouts yet." />
      ) : (
        workouts.map((workout) => (
          <Card key={workout.id}>
            <Text style={styles.workoutName}>{workout.name}</Text>
            <Text style={styles.muted}>Created {new Date(workout.created_at).toLocaleDateString()}</Text>
          </Card>
        ))
      )}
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
  workoutName: {
    fontSize: 16,
    fontWeight: "600",
    marginBottom: 4,
  },
  muted: {
    color: "#64748b",
  },
});
