import React from "react";
import { StyleSheet, Text } from "react-native";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { Screen } from "@/components/Screen";
import { useAuth } from "@/services/auth-provider";
import { useOfflineSync } from "@/hooks/useOfflineSync";

export default function ProfileScreen() {
  const { user, signOut } = useAuth();
  const { lastSyncAt, pending, authError, runSync } = useOfflineSync();

  return (
    <Screen>
      <Text style={styles.title}>Profile</Text>
      <Card>
        <Text style={styles.label}>Signed in as</Text>
        <Text style={styles.value}>{user?.email ?? ""}</Text>
      </Card>

      <Card>
        <Text style={styles.label}>Sync status</Text>
        <Text style={styles.value}>Pending: {pending}</Text>
        <Text style={styles.value}>Last sync: {lastSyncAt ? new Date(lastSyncAt).toLocaleString() : "Never"}</Text>
        {authError ? <Text style={styles.error}>{authError}</Text> : null}
        <Button label="Sync now" onPress={runSync} />
      </Card>

      <Button label="Sign out" onPress={signOut} variant="secondary" />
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
  label: {
    color: "#64748b",
    marginBottom: 6,
  },
  value: {
    fontWeight: "600",
    marginBottom: 6,
  },
  error: {
    color: "#ef4444",
    marginBottom: 6,
  },
});
