import React, { useEffect, useState } from "react";
import { Alert, StyleSheet, Text, TouchableOpacity } from "react-native";
import { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { useNavigation } from "@react-navigation/native";
import { Card } from "@/components/Card";
import { ListEmpty } from "@/components/ListEmpty";
import { Screen } from "@/components/Screen";
import { useAuth } from "@/services/auth-provider";
import { loadSessions } from "@/services/data";
import { SessionWithSets } from "@/types/models";
import { RootStackParamList } from "@/navigation/RootNavigator";
import { formatDateShort } from "@/utils/dates";

export default function HistoryScreen() {
  const { user } = useAuth();
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  const [sessions, setSessions] = useState<SessionWithSets[]>([]);

  useEffect(() => {
    if (!user) return;
    loadSessions(user.id)
      .then(setSessions)
      .catch((error) => {
        Alert.alert("Session expired", String((error as Error).message ?? "Please sign in again."));
      });
  }, [user]);

  return (
    <Screen>
      <Text style={styles.title}>History</Text>
      {sessions.length === 0 ? (
        <ListEmpty message="No sessions logged." />
      ) : (
        sessions.map((entry) => (
          <TouchableOpacity
            key={entry.session.id}
            onPress={() => navigation.navigate("SessionDetail", { sessionId: entry.session.id })}
          >
            <Card>
              <Text style={styles.sessionTitle}>Session</Text>
              <Text style={styles.muted}>Date: {formatDateShort(entry.session.started_at)}</Text>
              <Text style={styles.muted}>Sets: {entry.sets.length}</Text>
            </Card>
          </TouchableOpacity>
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
  sessionTitle: {
    fontSize: 16,
    fontWeight: "600",
  },
  muted: {
    color: "#64748b",
    marginTop: 4,
  },
});
