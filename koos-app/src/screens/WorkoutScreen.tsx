import React, { useState, useRef } from 'react';
import {
  View,
  Text,
  TouchableOpacity,
  StyleSheet,
  Animated,
} from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Svg, { Circle } from 'react-native-svg';
import { Colors, Spacing, Radius, Typography } from '../theme';
import { LIVE_WORKOUT } from '../mockData';

function FormRing({ score, size = 80 }: { score: number; size?: number }) {
  const strokeWidth = 5;
  const r = (size - strokeWidth) / 2;
  const cx = size / 2;
  const cy = size / 2;
  const circumference = 2 * Math.PI * r;
  const progress = score / 10;
  const dashOffset = circumference * (1 - progress);

  const color =
    score >= 8.5 ? Colors.success : score >= 7 ? Colors.accent : Colors.warning;

  return (
    <Svg width={size} height={size} style={{ transform: [{ rotate: '-90deg' }] }}>
      {/* Track */}
      <Circle
        cx={cx}
        cy={cy}
        r={r}
        stroke={Colors.border}
        strokeWidth={strokeWidth}
        fill="none"
      />
      {/* Progress */}
      <Circle
        cx={cx}
        cy={cy}
        r={r}
        stroke={color}
        strokeWidth={strokeWidth}
        fill="none"
        strokeDasharray={circumference}
        strokeDashoffset={dashOffset}
        strokeLinecap="round"
      />
    </Svg>
  );
}

export function WorkoutScreen() {
  const insets = useSafeAreaInsets();
  const [active, setActive] = useState(false);
  const [reps, setReps] = useState(LIVE_WORKOUT.reps);
  const [feedbackIdx, setFeedbackIdx] = useState(0);
  const pulseAnim = useRef(new Animated.Value(1)).current;

  const feedbackMessages = [
    'Knieën meer naar buiten',
    'Houd rug recht',
    'Dieper zakken',
    'Goed tempo, doorgaan',
  ];

  const formScores = LIVE_WORKOUT.sessionFormScores;
  const avgForm =
    formScores.reduce((a, b) => a + b, 0) / formScores.length;

  const handleToggle = () => {
    setActive((v) => !v);
    if (!active) {
      Animated.loop(
        Animated.sequence([
          Animated.timing(pulseAnim, {
            toValue: 1.08,
            duration: 800,
            useNativeDriver: true,
          }),
          Animated.timing(pulseAnim, {
            toValue: 1,
            duration: 800,
            useNativeDriver: true,
          }),
        ])
      ).start();
    } else {
      pulseAnim.setValue(1);
    }
  };

  const handleRepAdd = () => {
    setReps((r) => r + 1);
    setFeedbackIdx((i) => (i + 1) % feedbackMessages.length);
  };

  return (
    <View style={[styles.container, { paddingTop: insets.top }]}>
      {/* Header */}
      <View style={styles.header}>
        <View>
          <Text style={styles.headerLabel}>HUIDIGE OEFENING</Text>
          <Text style={styles.exerciseName}>{LIVE_WORKOUT.exerciseName}</Text>
        </View>

        <View style={styles.connectionBadge}>
          <View style={[styles.dot, active && styles.dotActive]} />
          <Text style={[styles.connectionText, active && { color: Colors.success }]}>
            {active ? 'KOOS LIVE' : 'STANDBY'}
          </Text>
        </View>
      </View>

      {/* Rep Counter */}
      <View style={styles.repSection}>
        <Text style={styles.repLabel}>REPS</Text>
        <Animated.View style={{ transform: [{ scale: pulseAnim }] }}>
          <TouchableOpacity onPress={handleRepAdd} activeOpacity={0.7} disabled={!active}>
            <Text style={[styles.repCount, !active && styles.repCountInactive]}>
              {reps}
            </Text>
          </TouchableOpacity>
        </Animated.View>
        {active && (
          <Text style={styles.repHint}>Tik om rep te tellen</Text>
        )}
      </View>

      {/* Form Score */}
      <View style={styles.formSection}>
        <View style={styles.formRingContainer}>
          <FormRing score={LIVE_WORKOUT.formScore} size={100} />
          <View style={styles.formScoreInner}>
            <Text style={styles.formScoreValue}>{LIVE_WORKOUT.formScore.toFixed(1)}</Text>
          </View>
        </View>

        <View style={styles.formInfo}>
          <Text style={styles.formLabel}>FORM SCORE</Text>
          <Text style={styles.formSub}>Laatste rep</Text>

          <View style={styles.sessionScores}>
            {formScores.map((s, i) => (
              <View
                key={i}
                style={[
                  styles.scoreBar,
                  {
                    height: (s / 10) * 36,
                    backgroundColor:
                      s >= 8.5
                        ? Colors.success
                        : s >= 7
                          ? Colors.accent
                          : Colors.warning,
                    opacity: i === formScores.length - 1 ? 1 : 0.5,
                  },
                ]}
              />
            ))}
          </View>
          <Text style={styles.avgLabel}>Gem. {avgForm.toFixed(1)} / 10</Text>
        </View>
      </View>

      {/* Feedback */}
      <View style={styles.feedbackCard}>
        <Text style={styles.feedbackEyebrow}>REAL-TIME FEEDBACK</Text>
        <Text style={styles.feedbackText}>{feedbackMessages[feedbackIdx]}</Text>
      </View>

      {/* Start / Stop */}
      <View style={styles.ctaContainer}>
        <TouchableOpacity
          style={styles.ctaButton}
          activeOpacity={0.85}
          onPress={handleToggle}
        >
          <LinearGradient
            colors={active ? ['#1A1A1A', '#111111'] : [Colors.accent, '#0099CC']}
            style={styles.ctaGradient}
            start={{ x: 0, y: 0 }}
            end={{ x: 1, y: 0 }}
          >
            <Text style={[styles.ctaText, active && { color: Colors.text }]}>
              {active ? 'STOP WORKOUT' : 'START WORKOUT'}
            </Text>
          </LinearGradient>
        </TouchableOpacity>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: Colors.bg, paddingHorizontal: Spacing.md },

  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'flex-start',
    paddingVertical: Spacing.md,
  },
  headerLabel: { ...Typography.label, color: Colors.textSecondary, marginBottom: 4 },
  exerciseName: {
    fontSize: 32,
    fontWeight: '800',
    color: Colors.text,
    letterSpacing: -0.5,
  },
  connectionBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    backgroundColor: Colors.surface,
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: Radius.full,
    borderWidth: 1,
    borderColor: Colors.border,
  },
  dot: { width: 6, height: 6, borderRadius: 3, backgroundColor: Colors.textMuted },
  dotActive: { backgroundColor: Colors.success },
  connectionText: { fontSize: 11, fontWeight: '700', color: Colors.textSecondary, letterSpacing: 1 },

  // Rep Counter
  repSection: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: Spacing.lg,
  },
  repLabel: { ...Typography.label, color: Colors.accent, marginBottom: Spacing.sm },
  repCount: {
    fontSize: 140,
    fontWeight: '900',
    color: Colors.text,
    letterSpacing: -6,
    lineHeight: 140,
    includeFontPadding: false,
    textShadowColor: 'rgba(0, 200, 255, 0.3)',
    textShadowOffset: { width: 0, height: 0 },
    textShadowRadius: 40,
  },
  repCountInactive: { color: Colors.textMuted, textShadowColor: 'transparent' },
  repHint: { ...Typography.caption, color: Colors.textSecondary, marginTop: Spacing.sm },

  // Form
  formSection: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: Colors.surface,
    borderRadius: Radius.lg,
    padding: Spacing.md,
    gap: Spacing.lg,
    borderWidth: 1,
    borderColor: Colors.border,
    marginBottom: Spacing.md,
  },
  formRingContainer: {
    position: 'relative',
    width: 100,
    height: 100,
    alignItems: 'center',
    justifyContent: 'center',
  },
  formScoreInner: {
    position: 'absolute',
    alignItems: 'center',
    justifyContent: 'center',
  },
  formScoreValue: {
    fontSize: 26,
    fontWeight: '800',
    color: Colors.text,
  },
  formInfo: { flex: 1 },
  formLabel: { ...Typography.label, color: Colors.textSecondary },
  formSub: { ...Typography.caption, color: Colors.textMuted, marginBottom: Spacing.sm },
  sessionScores: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    gap: 4,
    height: 40,
    marginBottom: 4,
  },
  scoreBar: {
    flex: 1,
    borderRadius: 2,
    maxWidth: 16,
  },
  avgLabel: { ...Typography.caption, color: Colors.textSecondary },

  // Feedback
  feedbackCard: {
    backgroundColor: Colors.accentDim,
    borderRadius: Radius.md,
    padding: Spacing.md,
    borderWidth: 1,
    borderColor: 'rgba(0, 200, 255, 0.2)',
    marginBottom: Spacing.md,
  },
  feedbackEyebrow: { ...Typography.label, color: Colors.accent, marginBottom: 6 },
  feedbackText: { ...Typography.bodyBold, color: Colors.text },

  // CTA
  ctaContainer: { paddingBottom: Spacing.xl },
  ctaButton: { borderRadius: Radius.lg, overflow: 'hidden' },
  ctaGradient: {
    paddingVertical: 18,
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: Radius.lg,
  },
  ctaText: {
    fontSize: 15,
    fontWeight: '800',
    color: Colors.bg,
    letterSpacing: 2,
  },
});
