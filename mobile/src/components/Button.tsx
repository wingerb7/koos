import React from "react";
import { Pressable, StyleSheet, Text } from "react-native";

export function Button({
  label,
  onPress,
  variant = "primary",
  disabled,
}: {
  label: string;
  onPress: () => void;
  variant?: "primary" | "secondary";
  disabled?: boolean;
}) {
  const textStyle = variant === "secondary" ? styles.textSecondary : styles.textPrimary;

  return (
    <Pressable
      style={[
        styles.base,
        variant === "secondary" ? styles.secondary : styles.primary,
        disabled ? styles.disabled : null,
      ]}
      onPress={onPress}
      disabled={disabled}
    >
      <Text style={[styles.text, textStyle]}>{label}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  base: {
    paddingVertical: 12,
    paddingHorizontal: 16,
    borderRadius: 10,
    alignItems: "center",
    marginVertical: 6,
  },
  primary: {
    backgroundColor: "#0f172a",
  },
  secondary: {
    backgroundColor: "#e2e8f0",
  },
  disabled: {
    opacity: 0.6,
  },
  text: {
    fontSize: 16,
    fontWeight: "600",
  },
  textPrimary: {
    color: "#ffffff",
  },
  textSecondary: {
    color: "#0f172a",
  },
});
