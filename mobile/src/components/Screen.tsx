import React from "react";
import { RefreshControlProps, ScrollView, StyleSheet, View } from "react-native";

export function Screen({
  children,
  scroll = true,
  refreshControl,
}: {
  children: React.ReactNode;
  scroll?: boolean;
  refreshControl?: React.ReactElement<RefreshControlProps>;
}) {
  if (scroll) {
    return (
      <ScrollView contentContainerStyle={styles.container} keyboardShouldPersistTaps="handled" refreshControl={refreshControl}>
        {children}
      </ScrollView>
    );
  }

  return <View style={styles.container}>{children}</View>;
}

const styles = StyleSheet.create({
  container: {
    padding: 20,
    backgroundColor: "#f8fafc",
    flexGrow: 1,
  },
});
