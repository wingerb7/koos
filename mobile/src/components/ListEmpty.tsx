import React from "react";
import { StyleSheet, Text, View } from "react-native";

export function ListEmpty({ message }: { message: string }) {
  return (
    <View style={styles.container}>
      <Text style={styles.text}>{message}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    padding: 24,
    alignItems: "center",
  },
  text: {
    color: "#64748b",
  },
});
