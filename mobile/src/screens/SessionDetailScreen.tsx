import React, { useEffect, useState } from "react";
import { StyleSheet, Text } from "react-native";
import { RouteProp, useRoute } from "@react-navigation/native";
import { Card } from "@/components/Card";
import { ListEmpty } from "@/components/ListEmpty";
import { Screen } from "@/components/Screen";
import { getCachedSessions } from "@/services/cache";
import { RootStackParamList } from "@/navigation/RootNavigator";
import { SessionWithSets } from "@/types/models";
import { formatDateShort } from "@/utils/dates";

export default function SessionDetailScreen() {
  const route = useRoute<RouteProp<RootStackParamList, "SessionDetail">>();
  const [sessionEntry, setSessionEntry] = useState<SessionWithSets | null>(null);

  useEffect(() => {
    getCachedSessions().then((sessions) => {
      const match = sessions.find((entry) => entry.session.id === route.params.sessionId) ?? null;
      setSessionEntry(match);
    });
  }, [route.params.sessionId]);

  if (!sessionEntry) {
    return (
      <Screen>
        <ListEmpty message="Session not found." />
      </Screen>
    );
  }

  return (
    <Screen>
      <Text style={styles.title}>Session detail</Text>
      <Card>
        <Text style={styles.muted}>Date: {formatDateShort(sessionEntry.session.started_at)}</Text>
        <Text style={styles.muted}>Workout ID: {sessionEntry.session.workout_id}</Text>
      </Card>

      <Card>
        <Text style={styles.sectionTitle}>Sets</Text>
        {sessionEntry.sets.length === 0 ? (
          <ListEmpty message="No sets logged." />
        ) : (
          sessionEntry.sets.map((set) => (
            <Text key={set.id} style={styles.setRow}>
              {set.exercise} - {set.reps} reps @ {set.weight} kg
            </Text>
          ))
        )}
      </Card>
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
  muted: {
    color: "#64748b",
    marginBottom: 6,
  },
  setRow: {
    marginBottom: 6,
  },
});
