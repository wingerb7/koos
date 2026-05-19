import React from 'react';
import {
  View,
  Text,
  ScrollView,
  TouchableOpacity,
  StyleSheet,
  useWindowDimensions,
} from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Colors, Spacing, Radius, Typography } from '../theme';
import { TrendChart } from '../components/TrendChart';
import {
  CALENDAR_AGE,
  CURRENT_MOBILITY_AGE,
  MOBILITY_DELTA,
  mobilityHistory,
  lastWorkout,
} from '../mockData';
import type { BottomTabNavigationProp } from '@react-navigation/bottom-tabs';
import type { TabParamList } from '../navigation/RootNavigator';

type Props = {
  navigation: BottomTabNavigationProp<TabParamList, 'Dashboard'>;
};

export function DashboardScreen({ navigation }: Props) {
  const insets = useSafeAreaInsets();
  const { width } = useWindowDimensions();
  const chartWidth = width - Spacing.md * 2 - Spacing.md * 2;

  const chartData = mobilityHistory.map((p) => ({
    label: p.date,
    value: p.mobilityAge,
  }));

  const deltaLabel =
    MOBILITY_DELTA > 0
      ? `${MOBILITY_DELTA} jaar jonger`
      : MOBILITY_DELTA < 0
        ? `${Math.abs(MOBILITY_DELTA)} jaar ouder`
        : 'Gelijk aan kalenderleeftijd';

  const deltaPositive = MOBILITY_DELTA > 0;

  return (
    <View style={styles.container}>
      <ScrollView
        contentContainerStyle={[styles.scroll, { paddingTop: insets.top + Spacing.md }]}
        showsVerticalScrollIndicator={false}
      >
        {/* Header */}
        <View style={styles.header}>
          <Text style={styles.logo}>KOOS</Text>
          <View style={styles.headerRight}>
            <View style={styles.deviceBadge}>
              <View style={styles.dot} />
              <Text style={styles.deviceText}>LIVE</Text>
            </View>
          </View>
        </View>

        {/* Mobility Age Card */}
        <View style={styles.maCard}>
          <LinearGradient
            colors={['#0E1A22', '#080808']}
            style={styles.maGradient}
            start={{ x: 0, y: 0 }}
            end={{ x: 1, y: 1 }}
          >
            <Text style={styles.maLabel}>MOBILITY AGE™</Text>

            <View style={styles.maScoreRow}>
              <Text style={styles.maScore}>{CURRENT_MOBILITY_AGE}</Text>
              <View style={styles.maScoreSuffix}>
                <Text style={styles.maUnit}>jr</Text>
              </View>
            </View>

            {/* Glow ring */}
            <View style={styles.maGlow} pointerEvents="none" />

            {/* Calendar comparison */}
            <View style={styles.maDeltaRow}>
              <View
                style={[
                  styles.maDeltaBadge,
                  { backgroundColor: deltaPositive ? Colors.successDim : Colors.accentDim },
                ]}
              >
                <Text
                  style={[
                    styles.maDeltaText,
                    { color: deltaPositive ? Colors.success : Colors.danger },
                  ]}
                >
                  {deltaPositive ? '↓' : '↑'} {deltaLabel}
                </Text>
              </View>
            </View>

            <Text style={styles.maCalendar}>Kalenderleeftijd {CALENDAR_AGE}</Text>
          </LinearGradient>
        </View>

        {/* Trend Chart */}
        <View style={styles.section}>
          <View style={styles.sectionHeader}>
            <Text style={styles.sectionTitle}>Trend</Text>
            <Text style={styles.sectionSub}>90 dagen</Text>
          </View>

          <View style={styles.card}>
            <TrendChart
              data={chartData}
              width={chartWidth}
              height={120}
              minValue={28}
              maxValue={44}
              showLabels
            />
          </View>
        </View>

        {/* Last Workout */}
        <View style={styles.section}>
          <View style={styles.sectionHeader}>
            <Text style={styles.sectionTitle}>Laatste workout</Text>
            <Text style={styles.sectionSub}>{lastWorkout.date}</Text>
          </View>

          <View style={styles.card}>
            {lastWorkout.exercises.map((ex) => (
              <View key={ex.name} style={styles.exerciseRow}>
                <Text style={styles.exerciseName}>{ex.name}</Text>
                <View style={styles.exerciseMeta}>
                  <Text style={styles.exerciseReps}>{ex.reps} reps</Text>
                  <View style={styles.formScoreBadge}>
                    <Text style={styles.formScoreText}>{ex.formScore.toFixed(1)}</Text>
                  </View>
                </View>
              </View>
            ))}

            <View style={styles.divider} />

            <View style={styles.workoutSummary}>
              <View style={styles.summaryItem}>
                <Text style={styles.summaryValue}>
                  {lastWorkout.exercises.reduce((s, e) => s + e.reps, 0)}
                </Text>
                <Text style={styles.summaryLabel}>REPS</Text>
              </View>
              <View style={styles.summaryItem}>
                <Text style={styles.summaryValue}>
                  {(
                    lastWorkout.exercises.reduce((s, e) => s + e.formScore, 0) /
                    lastWorkout.exercises.length
                  ).toFixed(1)}
                </Text>
                <Text style={styles.summaryLabel}>FORM</Text>
              </View>
              <View style={styles.summaryItem}>
                <Text style={[styles.summaryValue, { color: Colors.success }]}>
                  {lastWorkout.mobilityAgeDelta > 0 ? '+' : ''}
                  {lastWorkout.mobilityAgeDelta}
                </Text>
                <Text style={styles.summaryLabel}>MA DELTA</Text>
              </View>
            </View>
          </View>
        </View>

        {/* CTA */}
        <TouchableOpacity
          style={styles.ctaButton}
          activeOpacity={0.85}
          onPress={() => navigation.navigate('Workout')}
        >
          <LinearGradient
            colors={[Colors.accent, '#0099CC']}
            style={styles.ctaGradient}
            start={{ x: 0, y: 0 }}
            end={{ x: 1, y: 0 }}
          >
            <Text style={styles.ctaText}>START WORKOUT</Text>
          </LinearGradient>
        </TouchableOpacity>

        <View style={{ height: Spacing.xxl }} />
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: Colors.bg },
  scroll: { paddingHorizontal: Spacing.md },

  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: Spacing.lg,
  },
  logo: {
    fontSize: 22,
    fontWeight: '900',
    color: Colors.text,
    letterSpacing: 4,
  },
  headerRight: { flexDirection: 'row', alignItems: 'center', gap: Spacing.sm },
  deviceBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    backgroundColor: Colors.successDim,
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: Radius.full,
  },
  dot: { width: 6, height: 6, borderRadius: 3, backgroundColor: Colors.success },
  deviceText: { fontSize: 11, fontWeight: '700', color: Colors.success, letterSpacing: 1 },

  // Mobility Age Card
  maCard: {
    borderRadius: Radius.xl,
    overflow: 'hidden',
    borderWidth: 1,
    borderColor: 'rgba(0, 200, 255, 0.15)',
    marginBottom: Spacing.lg,
  },
  maGradient: {
    padding: Spacing.xl,
    alignItems: 'center',
    position: 'relative',
  },
  maGlow: {
    position: 'absolute',
    top: '20%',
    alignSelf: 'center',
    width: 200,
    height: 200,
    borderRadius: 100,
    backgroundColor: 'rgba(0, 200, 255, 0.06)',
  },
  maLabel: {
    ...Typography.label,
    color: Colors.accent,
    marginBottom: Spacing.md,
  },
  maScoreRow: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    marginBottom: Spacing.md,
  },
  maScore: {
    fontSize: 112,
    fontWeight: '900',
    color: Colors.text,
    letterSpacing: -6,
    lineHeight: 110,
    includeFontPadding: false,
  },
  maScoreSuffix: { marginBottom: 18, marginLeft: 4 },
  maUnit: { fontSize: 28, fontWeight: '300', color: Colors.textSecondary },

  maDeltaRow: { marginBottom: Spacing.sm },
  maDeltaBadge: {
    paddingHorizontal: Spacing.md,
    paddingVertical: 6,
    borderRadius: Radius.full,
  },
  maDeltaText: { fontSize: 14, fontWeight: '700' },
  maCalendar: {
    ...Typography.caption,
    color: Colors.textSecondary,
    marginTop: Spacing.xs,
  },

  // Sections
  section: { marginBottom: Spacing.lg },
  sectionHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'baseline',
    marginBottom: Spacing.sm,
    paddingHorizontal: Spacing.xs,
  },
  sectionTitle: { ...Typography.bodyBold, color: Colors.text },
  sectionSub: { ...Typography.caption, color: Colors.textSecondary },

  card: {
    backgroundColor: Colors.surface,
    borderRadius: Radius.lg,
    padding: Spacing.md,
    borderWidth: 1,
    borderColor: Colors.border,
  },

  // Exercise rows
  exerciseRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingVertical: Spacing.sm,
  },
  exerciseName: { ...Typography.body, color: Colors.text },
  exerciseMeta: { flexDirection: 'row', alignItems: 'center', gap: Spacing.sm },
  exerciseReps: { ...Typography.caption, color: Colors.textSecondary },
  formScoreBadge: {
    backgroundColor: Colors.accentDim,
    paddingHorizontal: 8,
    paddingVertical: 2,
    borderRadius: Radius.sm,
  },
  formScoreText: { fontSize: 13, fontWeight: '700', color: Colors.accent },

  divider: { height: 1, backgroundColor: Colors.border, marginVertical: Spacing.sm },

  workoutSummary: {
    flexDirection: 'row',
    justifyContent: 'space-around',
    paddingTop: Spacing.xs,
  },
  summaryItem: { alignItems: 'center' },
  summaryValue: { ...Typography.large, color: Colors.text, fontSize: 28 },
  summaryLabel: { ...Typography.label, color: Colors.textSecondary, marginTop: 2 },

  // CTA
  ctaButton: {
    borderRadius: Radius.lg,
    overflow: 'hidden',
    marginTop: Spacing.sm,
  },
  ctaGradient: {
    paddingVertical: 18,
    alignItems: 'center',
    justifyContent: 'center',
  },
  ctaText: {
    fontSize: 15,
    fontWeight: '800',
    color: Colors.bg,
    letterSpacing: 2,
  },
});
