export const Colors = {
  bg: '#080808',
  surface: '#111111',
  surfaceElevated: '#1C1C1C',
  border: '#222222',

  accent: '#00C8FF',
  accentDim: 'rgba(0, 200, 255, 0.12)',
  accentBright: '#33D4FF',

  success: '#00E676',
  successDim: 'rgba(0, 230, 118, 0.12)',

  warning: '#FF6D00',
  danger: '#FF1744',

  text: '#FFFFFF',
  textSecondary: '#8A8A8A',
  textMuted: '#3A3A3A',

  tabBar: '#0C0C0C',
  tabBorder: '#1A1A1A',
};

export const Typography = {
  // Numbers
  giant: { fontSize: 96, fontWeight: '800' as const, letterSpacing: -4 },
  huge: { fontSize: 64, fontWeight: '800' as const, letterSpacing: -2 },
  large: { fontSize: 40, fontWeight: '700' as const, letterSpacing: -1 },
  xlarge: { fontSize: 48, fontWeight: '800' as const, letterSpacing: -2 },

  // Labels
  label: { fontSize: 11, fontWeight: '600' as const, letterSpacing: 2.5 },
  caption: { fontSize: 13, fontWeight: '400' as const },
  body: { fontSize: 15, fontWeight: '400' as const },
  bodyBold: { fontSize: 15, fontWeight: '600' as const },
  title: { fontSize: 20, fontWeight: '700' as const },
  heading: { fontSize: 28, fontWeight: '800' as const, letterSpacing: -0.5 },
};

export const Spacing = {
  xs: 4,
  sm: 8,
  md: 16,
  lg: 24,
  xl: 32,
  xxl: 48,
};

export const Radius = {
  sm: 8,
  md: 12,
  lg: 20,
  xl: 28,
  full: 9999,
};
