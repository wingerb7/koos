import React from 'react';
import { View, Text, StyleSheet } from 'react-native';
import Svg, { Path, Defs, LinearGradient, Stop, Circle, Line } from 'react-native-svg';
import { Colors, Typography } from '../theme';

interface DataPoint {
  label: string;
  value: number;
}

interface TrendChartProps {
  data: DataPoint[];
  width: number;
  height: number;
  minValue?: number;
  maxValue?: number;
  showLabels?: boolean;
  accentColor?: string;
}

function smoothPath(points: { x: number; y: number }[]): string {
  if (points.length < 2) return '';
  let d = `M ${points[0].x} ${points[0].y}`;
  for (let i = 1; i < points.length; i++) {
    const prev = points[i - 1];
    const curr = points[i];
    const cp1x = prev.x + (curr.x - prev.x) / 2.5;
    const cp1y = prev.y;
    const cp2x = prev.x + ((curr.x - prev.x) * 1.5) / 2.5;
    const cp2y = curr.y;
    d += ` C ${cp1x} ${cp1y} ${cp2x} ${cp2y} ${curr.x} ${curr.y}`;
  }
  return d;
}

export function TrendChart({
  data,
  width,
  height,
  minValue,
  maxValue,
  showLabels = false,
  accentColor = Colors.accent,
}: TrendChartProps) {
  const paddingX = 4;
  const paddingTop = 12;
  const paddingBottom = showLabels ? 28 : 8;
  const chartW = width - paddingX * 2;
  const chartH = height - paddingTop - paddingBottom;

  const values = data.map((d) => d.value);
  const min = minValue ?? Math.min(...values) - 1;
  const max = maxValue ?? Math.max(...values) + 1;
  const range = max - min || 1;

  const toX = (i: number) => paddingX + (i / (data.length - 1)) * chartW;
  const toY = (v: number) => paddingTop + ((max - v) / range) * chartH;

  const points = data.map((d, i) => ({ x: toX(i), y: toY(d.value) }));
  const linePath = smoothPath(points);

  // Fill path: line + down to bottom-right + across to bottom-left
  const last = points[points.length - 1];
  const first = points[0];
  const fillPath =
    linePath +
    ` L ${last.x} ${paddingTop + chartH} L ${first.x} ${paddingTop + chartH} Z`;

  const labelIndices =
    showLabels && data.length > 4
      ? [0, Math.floor((data.length - 1) / 2), data.length - 1]
      : data.map((_, i) => i);

  // Last point (current)
  const lastPoint = points[points.length - 1];
  const lastValue = data[data.length - 1].value;

  return (
    <View>
      <Svg width={width} height={height}>
        <Defs>
          <LinearGradient id="chartGrad" x1="0" y1="0" x2="0" y2="1">
            <Stop offset="0%" stopColor={accentColor} stopOpacity={0.25} />
            <Stop offset="100%" stopColor={accentColor} stopOpacity={0} />
          </LinearGradient>
        </Defs>

        {/* Fill */}
        <Path d={fillPath} fill="url(#chartGrad)" />

        {/* Line */}
        <Path
          d={linePath}
          stroke={accentColor}
          strokeWidth={2}
          fill="none"
          strokeLinecap="round"
          strokeLinejoin="round"
        />

        {/* End dot */}
        <Circle cx={lastPoint.x} cy={lastPoint.y} r={4} fill={accentColor} />
        <Circle cx={lastPoint.x} cy={lastPoint.y} r={8} fill={accentColor} opacity={0.2} />

        {/* Labels */}
        {showLabels &&
          labelIndices.map((i) => (
            <React.Fragment key={i}>
              <Line
                x1={toX(i)}
                y1={paddingTop + chartH + 4}
                x2={toX(i)}
                y2={paddingTop + chartH + 6}
                stroke={Colors.textMuted}
                strokeWidth={1}
              />
            </React.Fragment>
          ))}
      </Svg>

      {/* Text labels below SVG */}
      {showLabels && (
        <View style={[StyleSheet.absoluteFillObject, { top: height - paddingBottom + 8 }]}>
          <View style={styles.labelsRow}>
            {labelIndices.map((i) => (
              <Text key={i} style={styles.axisLabel}>
                {data[i].label}
              </Text>
            ))}
          </View>
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  labelsRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    paddingHorizontal: 4,
  },
  axisLabel: {
    ...Typography.caption,
    color: Colors.textSecondary,
    fontSize: 11,
  },
});
