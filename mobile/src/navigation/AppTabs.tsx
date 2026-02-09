import React from "react";
import { createBottomTabNavigator } from "@react-navigation/bottom-tabs";
import HomeScreen from "@/screens/HomeScreen";
import WorkoutLibraryScreen from "@/screens/WorkoutLibraryScreen";
import CreateSessionScreen from "@/screens/CreateSessionScreen";
import HistoryScreen from "@/screens/HistoryScreen";
import ProfileScreen from "@/screens/ProfileScreen";

export type AppTabsParamList = {
  Home: undefined;
  Workouts: undefined;
  Create: undefined;
  History: undefined;
  Profile: undefined;
};

const Tab = createBottomTabNavigator<AppTabsParamList>();

export default function AppTabs() {
  return (
    <Tab.Navigator screenOptions={{ headerShown: false }}>
      <Tab.Screen name="Home" component={HomeScreen} />
      <Tab.Screen name="Workouts" component={WorkoutLibraryScreen} />
      <Tab.Screen name="Create" component={CreateSessionScreen} />
      <Tab.Screen name="History" component={HistoryScreen} />
      <Tab.Screen name="Profile" component={ProfileScreen} />
    </Tab.Navigator>
  );
}
