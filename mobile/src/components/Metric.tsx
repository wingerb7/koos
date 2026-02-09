import React from "react";
import { StyleSheet, Text, View } from "react-native";

export function Metric({ label, value }: { label: string; value: string }) {
  return (
    <View style={styles.metric}>
      <Text style={styles.value}>{value}</Text>
      <Text style={styles.label}>{label}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  metric: {
    flex: 1,
    padding: 12,
    borderRadius: 12,
    backgroundColor: "#e2e8f0",
    marginRight: 10,
  },
  value: {
    fontSize: 20,
    fontWeight: "700",
    color: "#0f172a",
  },
  label: {
    marginTop: 4,
    fontSize: 12,
    color: "#475569",
  },
});
