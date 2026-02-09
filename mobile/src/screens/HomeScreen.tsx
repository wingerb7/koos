import React, { useCallback, useEffect, useState } from "react";
import { Alert, RefreshControl, StyleSheet, Text, View } from "react-native";
import { Card } from "@/components/Card";
import { Metric } from "@/components/Metric";
import { Screen } from "@/components/Screen";
import { useAuth } from "@/services/auth-provider";
import { loadSessions, loadWorkouts } from "@/services/data";
import { useOfflineSync } from "@/hooks/useOfflineSync";
import { SessionWithSets, Workout } from "@/types/models";
import { personalRecords, weeklyVolume } from "@/utils/metrics";

export default function HomeScreen() {
  const { user } = useAuth();
  const [workouts, setWorkouts] = useState<Workout[]>([]);
  const [sessions, setSessions] = useState<SessionWithSets[]>([]);
  const [refreshing, setRefreshing] = useState(false);
  const { pending } = useOfflineSync();

  const fetchData = useCallback(async () => {
    if (!user) return;
    try {
      const [nextWorkouts, nextSessions] = await Promise.all([
        loadWorkouts(user.id),
        loadSessions(user.id),
      ]);
      setWorkouts(nextWorkouts);
      setSessions(nextSessions);
    } catch (error) {
      Alert.alert("Session expired", String((error as Error).message ?? "Please sign in again."));
    }
  }, [user]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const onRefresh = async () => {
    setRefreshing(true);
    await fetchData();
    setRefreshing(false);
  };

  const volume = weeklyVolume(sessions);
  const prs = personalRecords(sessions).slice(0, 3);

  return (
    <Screen refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} />}>
      <Text style={styles.title}>Dashboard</Text>
      <Text style={styles.subtitle}>Weekly movement quality snapshot.</Text>

      <View style={styles.metricsRow}>
        <Metric label="Weekly volume" value={`${volume}`} />
        <Metric label="Workouts" value={`${workouts.length}`} />
      </View>

      <Card>
        <Text style={styles.cardTitle}>Personal records</Text>
        {prs.length === 0 ? (
          <Text style={styles.muted}>No PRs yet. Log your first session.</Text>
        ) : (
          prs.map((pr) => (
            <View key={pr.exercise} style={styles.prRow}>
              <Text style={styles.prName}>{pr.exercise}</Text>
              <Text style={styles.prValue}>{pr.weight} kg</Text>
            </View>
          ))
        )}
      </Card>

      <Card>
        <Text style={styles.cardTitle}>Sync status</Text>
        <Text style={styles.muted}>{pending} item(s) waiting to sync</Text>
      </Card>

      <View style={styles.refreshHint}>
        <Text style={styles.muted}>Pull to refresh</Text>
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  title: {
    fontSize: 26,
    fontWeight: "700",
    color: "#0f172a",
  },
  subtitle: {
    color: "#475569",
    marginBottom: 18,
  },
  metricsRow: {
    flexDirection: "row",
    marginBottom: 16,
  },
  cardTitle: {
    fontWeight: "600",
    marginBottom: 10,
    color: "#0f172a",
  },
  muted: {
    color: "#64748b",
  },
  prRow: {
    flexDirection: "row",
    justifyContent: "space-between",
    marginBottom: 8,
  },
  prName: {
    textTransform: "capitalize",
  },
  prValue: {
    fontWeight: "600",
  },
  refreshHint: {
    alignItems: "center",
    marginTop: 8,
  },
});
