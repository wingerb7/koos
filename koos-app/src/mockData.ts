export const CALENDAR_AGE = 42;
export const CURRENT_MOBILITY_AGE = 33;
export const MOBILITY_DELTA = CALENDAR_AGE - CURRENT_MOBILITY_AGE; // positive = younger

export interface MobilityDataPoint {
  date: string;
  mobilityAge: number;
}

export const mobilityHistory: MobilityDataPoint[] = [
  { date: '18 dec', mobilityAge: 41 },
  { date: '25 dec', mobilityAge: 40 },
  { date: '1 jan', mobilityAge: 40 },
  { date: '8 jan', mobilityAge: 39 },
  { date: '15 jan', mobilityAge: 38 },
  { date: '22 jan', mobilityAge: 38 },
  { date: '29 jan', mobilityAge: 37 },
  { date: '5 feb', mobilityAge: 36 },
  { date: '12 feb', mobilityAge: 36 },
  { date: '19 feb', mobilityAge: 35 },
  { date: '26 feb', mobilityAge: 34 },
  { date: '5 mrt', mobilityAge: 34 },
  { date: '12 mrt', mobilityAge: 33 },
];

export interface WorkoutSession {
  id: string;
  date: string;
  exercises: ExerciseResult[];
  mobilityAgeDelta: number; // change after this session
}

export interface ExerciseResult {
  name: string;
  reps: number;
  formScore: number; // 1–10
  rom: number; // degrees
  symmetry: number; // 0–1, 1 = perfect
}

export const lastWorkout: WorkoutSession = {
  id: 'w1',
  date: '16 mrt 2026',
  mobilityAgeDelta: -0.3,
  exercises: [
    { name: 'Squat', reps: 10, formScore: 8.4, rom: 118, symmetry: 0.94 },
    { name: 'Hip Hinge', reps: 10, formScore: 7.9, rom: 134, symmetry: 0.88 },
    { name: 'Overhead Press', reps: 8, formScore: 8.8, rom: 172, symmetry: 0.97 },
  ],
};

export interface ExerciseBreakdown {
  name: string;
  mobilityAge: number;
  trend: 'up' | 'down' | 'flat';
  trendValue: number;
  symmetryLeft: number;
  symmetryRight: number;
}

export const exerciseBreakdown: ExerciseBreakdown[] = [
  {
    name: 'Squat',
    mobilityAge: 31,
    trend: 'down',
    trendValue: 2,
    symmetryLeft: 47,
    symmetryRight: 53,
  },
  {
    name: 'Hip Hinge',
    mobilityAge: 34,
    trend: 'down',
    trendValue: 1,
    symmetryLeft: 44,
    symmetryRight: 56,
  },
  {
    name: 'Overhead Press',
    mobilityAge: 29,
    trend: 'down',
    trendValue: 3,
    symmetryLeft: 49,
    symmetryRight: 51,
  },
  {
    name: 'Lunge',
    mobilityAge: 38,
    trend: 'flat',
    trendValue: 0,
    symmetryLeft: 42,
    symmetryRight: 58,
  },
];

export const LIVE_WORKOUT = {
  exerciseName: 'Squat',
  reps: 7,
  formScore: 8.6,
  feedback: 'Knieën meer naar buiten',
  sessionFormScores: [8.2, 8.8, 7.9, 9.1, 8.5, 8.3, 8.6],
};
