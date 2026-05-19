import React, { useState } from 'react';
import {
  View,
  Text,
  ScrollView,
  TouchableOpacity,
  StyleSheet,
  useWindowDimensions,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Colors, Spacing, Radius, Typography } from '../theme';
import { TrendChart } from '../components/TrendChart';
import {
  mobilityHistory,
  exerciseBreakdown,
  CALENDAR_AGE,
  CURRENT_MOBILITY_AGE,
} from '../mockData';

const PERIODS = ['30d', '90d'] as const;
type Period = (typeof PERIODS)[number];

function SymmetryBar({ left, right, label }: { left: number; right: number; label: string }) {
  const deviation = Math.abs(left - right);
  const color =
    deviation <= 3 ? Colors.success : deviation <= 8 ? Colors.accent : Colors.warning;

  return (
    <View style={sym.container}>
      <View style={sym.row}>
        <Text style={sym.sideLabel}>L</Text>
        <View style={sym.track}>
          {/* Left bar — grows from center leftward */}
          <View style={sym.leftHalf}>
            <View
              style={[
                sym.bar,
                sym.barLeft,
                { width: `${left * 2}%`, backgroundColor: color },
              ]}
            />
          </View>
          <View style={sym.centerLine} />
          {/* Right bar — grows from center rightward */}
          <View style={sym.rightHalf}>
            <View
              style={[
                sym.bar,
                sym.barRight,
                { width: `${right * 2}%`, backgroundColor: color },
              ]}
            />
          </View>
        </View>
        <Text style={sym.sideLabel}>R</Text>
      </View>
      <View style={sym.footer}>
        <Text style={sym.leftPct}>{left}%</Text>
        <Text style={sym.symLabel}>{label}</Text>
        <Text style={sym.rightPct}>{right}%</Text>
      </View>
    </View>
  );
}

function ExerciseCard({ ex }: { ex: (typeof exerciseBreakdown)[0] }) {
  const trendColor =
    ex.trend === 'down' ? Colors.success : ex.trend === 'up' ? Colors.danger : Colors.textSecondary;
  const trendArrow = ex.trend === 'down' ? '↓' : ex.trend === 'up' ? '↑' : '→';

  return (
    <View style={card.container}>
      <View style={card.header}>
        <Text style={card.name}>{ex.name}</Text>
        <View style={card.maContainer}>
          <Text style={card.maValue}>{ex.mobilityAge}</Text>
          <Text style={card.maUnit}> jr</Text>
          <View style={[card.trendBadge, { backgroundColor: `${trendColor}18` }]}>
            <Text style={[card.trendText, { color: trendColor }]}>
              {trendArrow} {ex.trendValue > 0 ? ex.trendValue : '–'}
            </Text>
          </View>
        </View>
      </View>

      <SymmetryBar
        left={ex.symmetryLeft}
        right={ex.symmetryRight}
        label="Symmetrie"
      />
    </View>
  );
}

export function ProgressScreen() {
  const insets = useSafeAreaInsets();
  const { width } = useWindowDimensions();
  const [period, setPeriod] = useState<Period>('90d');
  const chartWidth = width - Spacing.md * 2 - Spacing.md * 2;

  const filteredHistory =
    period === '30d' ? mobilityHistory.slice(-5) : mobilityHistory;

  const chartData = filteredHistory.map((p) => ({
    label: p.date,
    value: p.mobilityAge,
  }));

  const improvement = filteredHistory[0].mobilityAge - filteredHistory[filteredHistory.length - 1].mobilityAge;

  return (
    <View style={styles.container}>
      <ScrollView
        contentContainerStyle={[styles.scroll, { paddingTop: insets.top + Spacing.md }]}
        showsVerticalScrollIndicator={false}
      >
        {/* Header */}
        <View style={styles.header}>
          <Text style={styles.title}>Progressie</Text>
          <View style={styles.periodSelector}>
            {PERIODS.map((p) => (
              <TouchableOpacity
                key={p}
                style={[styles.periodBtn, period === p && styles.periodBtnActive]}
                onPress={() => setPeriod(p)}
              >
                <Text
                  style={[styles.periodText, period === p && styles.periodTextActive]}
                >
                  {p}
                </Text>
              </TouchableOpacity>
            ))}
          </View>
        </View>

        {/* Mobility Age summary */}
        <View style={styles.summaryRow}>
          <View style={styles.summaryCard}>
            <Text style={styles.summaryValue}>{CURRENT_MOBILITY_AGE}</Text>
            <Text style={styles.summaryLabel}>MOBILITY AGE™</Text>
          </View>
          <View style={styles.summaryCard}>
            <Text style={[styles.summaryValue, { color: Colors.success }]}>
              −{improvement}
            </Text>
            <Text style={styles.summaryLabel}>VERBETERD ({period})</Text>
          </View>
          <View style={styles.summaryCard}>
            <Text style={[styles.summaryValue, { color: Colors.accent }]}>
              {CALENDAR_AGE - CURRENT_MOBILITY_AGE}
            </Text>
            <Text style={styles.summaryLabel}>JR JONGER</Text>
          </View>
        </View>

        {/* Trend chart */}
        <View style={styles.section}>
          <View style={styles.sectionHeader}>
            <Text style={styles.sectionTitle}>Mobility Age™ trend</Text>
            <Text style={styles.sectionSub}>Lager = beter</Text>
          </View>
          <View style={styles.card}>
            {/* Y-axis hints */}
            <View style={styles.yAxis}>
              <Text style={styles.yLabel}>{Math.max(...filteredHistory.map(d => d.mobilityAge))}</Text>
              <Text style={styles.yLabel}>{Math.min(...filteredHistory.map(d => d.mobilityAge))}</Text>
            </View>
            <TrendChart
              data={chartData}
              width={chartWidth - 28}
              height={140}
              minValue={28}
              maxValue={44}
              showLabels
            />
          </View>
        </View>

        {/* Per exercise */}
        <View style={styles.section}>
          <View style={styles.sectionHeader}>
            <Text style={styles.sectionTitle}>Per oefening</Text>
          </View>
          {exerciseBreakdown.map((ex) => (
            <ExerciseCard key={ex.name} ex={ex} />
          ))}
        </View>

        <View style={{ height: Spacing.xxl }} />
      </ScrollView>
    </View>
  );
}

// Card styles
const card = StyleSheet.create({
  container: {
    backgroundColor: Colors.surface,
    borderRadius: Radius.lg,
    padding: Spacing.md,
    marginBottom: Spacing.sm,
    borderWidth: 1,
    borderColor: Colors.border,
  },
  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: Spacing.sm,
  },
  name: { ...Typography.bodyBold, color: Colors.text },
  maContainer: { flexDirection: 'row', alignItems: 'baseline' },
  maValue: { fontSize: 24, fontWeight: '800', color: Colors.text },
  maUnit: { fontSize: 14, color: Colors.textSecondary, marginRight: 8 },
  trendBadge: {
    paddingHorizontal: 8,
    paddingVertical: 2,
    borderRadius: Radius.full,
  },
  trendText: { fontSize: 12, fontWeight: '700' },
});

// Symmetry bar styles
const sym = StyleSheet.create({
  container: { marginTop: 4 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  sideLabel: { fontSize: 11, fontWeight: '700', color: Colors.textSecondary, width: 12 },
  track: {
    flex: 1,
    height: 8,
    flexDirection: 'row',
    borderRadius: 4,
    overflow: 'hidden',
    backgroundColor: Colors.border,
  },
  leftHalf: { flex: 1, flexDirection: 'row', justifyContent: 'flex-end' },
  rightHalf: { flex: 1, flexDirection: 'row' },
  centerLine: { width: 1, backgroundColor: Colors.bg, zIndex: 1 },
  bar: { height: 8 },
  barLeft: { borderRadius: 4 },
  barRight: { borderRadius: 4 },
  footer: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginTop: 4,
  },
  leftPct: { fontSize: 11, color: Colors.textSecondary },
  rightPct: { fontSize: 11, color: Colors.textSecondary },
  symLabel: { fontSize: 11, color: Colors.textMuted },
});

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: Colors.bg },
  scroll: { paddingHorizontal: Spacing.md },

  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: Spacing.lg,
  },
  title: { ...Typography.heading, color: Colors.text },
  periodSelector: {
    flexDirection: 'row',
    backgroundColor: Colors.surface,
    borderRadius: Radius.md,
    padding: 3,
    borderWidth: 1,
    borderColor: Colors.border,
  },
  periodBtn: {
    paddingHorizontal: 16,
    paddingVertical: 6,
    borderRadius: Radius.sm,
  },
  periodBtnActive: { backgroundColor: Colors.accent },
  periodText: { fontSize: 13, fontWeight: '600', color: Colors.textSecondary },
  periodTextActive: { color: Colors.bg },

  summaryRow: {
    flexDirection: 'row',
    gap: Spacing.sm,
    marginBottom: Spacing.lg,
  },
  summaryCard: {
    flex: 1,
    backgroundColor: Colors.surface,
    borderRadius: Radius.md,
    padding: Spacing.md,
    alignItems: 'center',
    borderWidth: 1,
    borderColor: Colors.border,
  },
  summaryValue: {
    fontSize: 28,
    fontWeight: '800',
    color: Colors.text,
    letterSpacing: -1,
  },
  summaryLabel: { ...Typography.label, color: Colors.textSecondary, marginTop: 4, textAlign: 'center' },

  section: { marginBottom: Spacing.md },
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
    flexDirection: 'row',
    alignItems: 'flex-start',
  },
  yAxis: {
    justifyContent: 'space-between',
    paddingVertical: 12,
    marginRight: 6,
    height: 140,
  },
  yLabel: { fontSize: 10, color: Colors.textSecondary },
});
