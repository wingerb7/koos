import React from 'react';
import { StatusBar } from 'expo-status-bar';
import { DarkTheme, NavigationContainer } from '@react-navigation/native';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { RootNavigator } from './src/navigation/RootNavigator';
import { Colors } from './src/theme';

export default function App() {
  return (
    <SafeAreaProvider>
      <NavigationContainer
        theme={{
          ...DarkTheme,
          colors: {
            ...DarkTheme.colors,
            primary: Colors.accent,
            background: Colors.bg,
            card: Colors.surface,
            text: Colors.text,
            border: Colors.border,
            notification: Colors.accent,
          },
        }}
      >
        <StatusBar style="light" backgroundColor={Colors.bg} />
        <RootNavigator />
      </NavigationContainer>
    </SafeAreaProvider>
  );
}
