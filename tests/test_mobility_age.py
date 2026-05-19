"""Tests for src/movement/mobility_age.py.

Tests are organised by scenario first (the "KOOS moment" of understanding),
then by algorithmic unit. No hardware or model required — pure computation.
"""

from __future__ import annotations

import pytest

from src.movement.analyzer import SessionResult
from src.movement.mobility_age import (
    CONSISTENCY_BONUS_STD,
    CONSISTENCY_BONUS_YEARS,
    CONSISTENCY_MALUS_STD,
    CONSISTENCY_MALUS_YEARS,
    MobilityAgeResult,
    UserProfile,
    _AGE_CEILING,
    _AGE_FLOOR,
    _consistency_adjustment,
    _interpolate_age_from_depth,
    _interpolate_age_from_form,
    _interpolate_age_from_symmetry,
    _interpret,
    compute_mobility_age,
)

# ---------------------------------------------------------------------------
# Fixtures — reusable SessionResult presets
# ---------------------------------------------------------------------------


def _session(
    *,
    avg_form_score: float = 7.5,
    symmetry_score: float = 0.92,
    max_depth_angle: float = 88.0,
    reps: int = 5,
    per_rep_scores: list[float] | None = None,
) -> SessionResult:
    """Build a SessionResult with sensible defaults."""
    if per_rep_scores is None:
        per_rep_scores = [avg_form_score] * reps
    return SessionResult(
        reps=reps,
        avg_form_score=avg_form_score,
        symmetry_score=symmetry_score,
        max_depth_angle=max_depth_angle,
        per_rep_scores=per_rep_scores,
        feedback=[],
    )


def _profile(age: int, gender: str = "male") -> UserProfile:
    return UserProfile(calendar_age=age, gender=gender)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# Scenario tests — the human story behind the metric
# ---------------------------------------------------------------------------


class TestScenarios:
    """End-to-end scenario tests that verify the metric tells the right story."""

    def test_young_athlete_scores_well_below_calendar_age(self) -> None:
        """25-year-old with a near-perfect squat should move younger than 25."""
        session = _session(
            avg_form_score=9.2,
            symmetry_score=0.97,
            max_depth_angle=72.0,    # well below the 20-29 norm of 85°
            per_rep_scores=[9.0, 9.2, 9.4, 9.1, 9.3],
        )
        result = compute_mobility_age(session, _profile(25))
        assert result.mobility_age < 25.0, (
            f"Expected mobility_age < 25, got {result.mobility_age}"
        )
        assert result.delta < 0

    def test_average_45_year_old_scores_near_calendar_age(self) -> None:
        """45-year-old meeting the 40-49 norms exactly should score around 45."""
        session = _session(
            avg_form_score=7.0,   # exactly the 40-49 norm floor
            symmetry_score=0.88,
            max_depth_angle=95.0,  # exactly the 40-49 norm ceiling
            per_rep_scores=[7.0, 7.0, 7.0, 7.0, 7.0],
        )
        result = compute_mobility_age(session, _profile(45))
        # Allow ±8 years around 45 — hitting norms exactly should land in the bracket
        assert 37.0 <= result.mobility_age <= 53.0, (
            f"Expected mobility_age near 45, got {result.mobility_age}"
        )

    def test_poor_moving_60_year_old_scores_above_calendar_age(self) -> None:
        """60-year-old with below-norm movement should have mobility_age > 60."""
        session = _session(
            avg_form_score=4.5,    # below the 60-69 norm of 6.0
            symmetry_score=0.60,
            max_depth_angle=118.0, # worse than the 60-69 norm of 108°
            per_rep_scores=[5.0, 4.5, 4.0, 5.0, 3.5],
        )
        result = compute_mobility_age(session, _profile(60))
        assert result.mobility_age > 60.0, (
            f"Expected mobility_age > 60, got {result.mobility_age}"
        )
        assert result.delta > 0

    def test_consistent_reps_lowers_mobility_age(self) -> None:
        """Two otherwise identical sessions: consistent reps → lower mobility age."""
        base = dict(
            avg_form_score=7.0,
            symmetry_score=0.88,
            max_depth_angle=90.0,
        )
        consistent = _session(
            **base,
            per_rep_scores=[7.0, 7.1, 6.9, 7.0, 7.0],   # stdev ≈ 0.07 < 0.5
        )
        inconsistent = _session(
            **base,
            per_rep_scores=[9.5, 4.5, 9.0, 5.0, 8.0],   # stdev ≈ 2.2 > 2.0
        )
        profile = _profile(40)
        r_consistent = compute_mobility_age(consistent, profile)
        r_inconsistent = compute_mobility_age(inconsistent, profile)
        assert r_consistent.mobility_age < r_inconsistent.mobility_age

    def test_female_profile_accepted(self) -> None:
        """Gender field should be stored without error (norms currently shared)."""
        session = _session()
        result = compute_mobility_age(session, UserProfile(calendar_age=35, gender="female"))
        assert isinstance(result.mobility_age, float)

    def test_single_rep_session_no_consistency_adjustment(self) -> None:
        """Only one rep → consistency adjustment should be 0."""
        session = _session(reps=1, per_rep_scores=[8.0])
        result = compute_mobility_age(session, _profile(30))
        assert result.component_scores["consistency_adjustment"] == 0.0


# ---------------------------------------------------------------------------
# Delta and interpretation
# ---------------------------------------------------------------------------


class TestDeltaAndInterpretation:
    def test_delta_equals_mobility_minus_calendar(self) -> None:
        session = _session()
        profile = _profile(40)
        result = compute_mobility_age(session, profile)
        assert result.delta == round(result.mobility_age - profile.calendar_age, 1)

    def test_interpretation_excellent_when_delta_le_minus5(self) -> None:
        result = _result_with_delta(-10.0)
        assert "jonger" in result.interpretation.lower()
        assert "uitstekend" in result.interpretation.lower()

    def test_interpretation_good_when_delta_between_minus5_and_0(self) -> None:
        result = _result_with_delta(-3.0)
        assert "op je leeftijd" in result.interpretation.lower()

    def test_interpretation_older_when_delta_between_1_and_8(self) -> None:
        result = _result_with_delta(5.0)
        assert "ouder" in result.interpretation.lower()
        assert "significant" not in result.interpretation.lower()

    def test_interpretation_significant_when_delta_above_8(self) -> None:
        result = _result_with_delta(12.0)
        assert "significant" in result.interpretation.lower()
        assert "KOOS" in result.interpretation


def _result_with_delta(delta: float) -> MobilityAgeResult:
    """Helper: build a MobilityAgeResult where delta is pre-set via interpretation."""
    return MobilityAgeResult(
        mobility_age=40.0 + delta,
        calendar_age=40,
        delta=delta,
        interpretation=_interpret(delta),
    )


# ---------------------------------------------------------------------------
# Consistency adjustment unit tests
# ---------------------------------------------------------------------------


class TestConsistencyAdjustment:
    def test_bonus_for_low_stdev(self) -> None:
        scores = [8.0, 8.1, 7.9, 8.0, 8.0]  # stdev ≈ 0.07
        adj = _consistency_adjustment(scores)
        assert adj == -CONSISTENCY_BONUS_YEARS

    def test_malus_for_high_stdev(self) -> None:
        scores = [9.5, 4.0, 9.5, 4.0, 9.5]  # stdev ≈ 2.9
        adj = _consistency_adjustment(scores)
        assert adj == +CONSISTENCY_MALUS_YEARS

    def test_no_adjustment_for_mid_range_stdev(self) -> None:
        # stdev between 0.5 and 2.0 → no adjustment
        scores = [8.0, 7.0, 8.5, 6.5, 7.5]  # stdev ≈ 0.79
        adj = _consistency_adjustment(scores)
        assert adj == 0.0

    def test_single_rep_no_adjustment(self) -> None:
        assert _consistency_adjustment([8.0]) == 0.0

    def test_empty_no_adjustment(self) -> None:
        assert _consistency_adjustment([]) == 0.0


# ---------------------------------------------------------------------------
# Depth interpolation unit tests
# ---------------------------------------------------------------------------


class TestDepthInterpolation:
    def test_better_than_best_norm_returns_floor(self) -> None:
        # Better than 85° (20-29 norm) → floor
        assert _interpolate_age_from_depth(60.0) == _AGE_FLOOR

    def test_exactly_at_best_norm_returns_floor(self) -> None:
        assert _interpolate_age_from_depth(85.0) == _AGE_FLOOR

    def test_worse_than_worst_norm_returns_ceiling(self) -> None:
        assert _interpolate_age_from_depth(130.0) == _AGE_CEILING

    def test_exactly_at_worst_norm_returns_ceiling(self) -> None:
        assert _interpolate_age_from_depth(115.0) == _AGE_CEILING

    def test_midpoint_between_brackets_is_interpolated(self) -> None:
        # Midpoint between 30-39 norm (90°) and 40-49 norm (95°) → age ≈ 40
        mid_angle = (90.0 + 95.0) / 2  # 92.5°
        age = _interpolate_age_from_depth(mid_angle)
        assert 34.9 < age < 45.1

    def test_monotonically_increases_with_angle(self) -> None:
        """Worse depth (higher angle) should always yield higher age."""
        angles = [70.0, 85.0, 90.0, 95.0, 100.0, 108.0, 115.0, 120.0]
        ages = [_interpolate_age_from_depth(a) for a in angles]
        assert ages == sorted(ages)


# ---------------------------------------------------------------------------
# Form interpolation unit tests
# ---------------------------------------------------------------------------


class TestFormInterpolation:
    def test_better_than_best_norm_returns_floor(self) -> None:
        # Better than 8.0 (20-29 norm) → floor
        assert _interpolate_age_from_form(9.5) == _AGE_FLOOR

    def test_exactly_at_best_norm_returns_floor(self) -> None:
        assert _interpolate_age_from_form(8.0) == _AGE_FLOOR

    def test_worse_than_worst_norm_returns_ceiling(self) -> None:
        assert _interpolate_age_from_form(3.0) == _AGE_CEILING

    def test_exactly_at_worst_norm_returns_ceiling(self) -> None:
        assert _interpolate_age_from_form(5.5) == _AGE_CEILING

    def test_midpoint_between_brackets_is_interpolated(self) -> None:
        # Midpoint between 30-39 norm (7.5) and 40-49 norm (7.0) → age ≈ 40
        mid_score = (7.5 + 7.0) / 2  # 7.25
        age = _interpolate_age_from_form(mid_score)
        assert 34.9 < age < 45.1

    def test_monotonically_decreases_with_score(self) -> None:
        """Better form (higher score) should always yield lower age."""
        scores = [9.5, 8.0, 7.5, 7.0, 6.5, 6.0, 5.5, 4.0]
        ages = [_interpolate_age_from_form(s) for s in scores]
        assert ages == sorted(ages)


# ---------------------------------------------------------------------------
# Symmetry interpolation unit tests
# ---------------------------------------------------------------------------


class TestSymmetryInterpolation:
    def test_perfect_symmetry_returns_floor(self) -> None:
        # symmetry_score=1.0 → scaled to 10.0 → floor
        assert _interpolate_age_from_symmetry(1.0) == _AGE_FLOOR

    def test_at_best_threshold_returns_floor(self) -> None:
        # 9.0/10 scaled → 0.9
        assert _interpolate_age_from_symmetry(0.9) == _AGE_FLOOR

    def test_worst_symmetry_returns_ceiling(self) -> None:
        # 5.0/10 scaled → 0.5
        assert _interpolate_age_from_symmetry(0.5) == _AGE_CEILING

    def test_zero_symmetry_returns_ceiling(self) -> None:
        assert _interpolate_age_from_symmetry(0.0) == _AGE_CEILING

    def test_midpoint_is_interpolated(self) -> None:
        # Midpoint between best (0.9) and worst (0.5) → midpoint of age range
        mid = (0.9 + 0.5) / 2  # 0.7
        age = _interpolate_age_from_symmetry(mid)
        mid_expected = (_AGE_FLOOR + _AGE_CEILING) / 2
        assert abs(age - mid_expected) < 1.0

    def test_monotonically_decreases_with_score(self) -> None:
        """Higher symmetry → younger movement age."""
        scores = [1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.3]
        ages = [_interpolate_age_from_symmetry(s) for s in scores]
        assert ages == sorted(ages)


# ---------------------------------------------------------------------------
# Component scores exposed in result
# ---------------------------------------------------------------------------


class TestComponentScores:
    def test_all_component_keys_present(self) -> None:
        result = compute_mobility_age(_session(), _profile(35))
        assert "depth_age" in result.component_scores
        assert "form_age" in result.component_scores
        assert "symmetry_age" in result.component_scores
        assert "consistency_adjustment" in result.component_scores

    def test_component_ages_within_valid_range(self) -> None:
        result = compute_mobility_age(_session(), _profile(35))
        for key in ("depth_age", "form_age", "symmetry_age"):
            val = result.component_scores[key]
            assert _AGE_FLOOR <= val <= _AGE_CEILING, (
                f"{key}={val} outside [{_AGE_FLOOR}, {_AGE_CEILING}]"
            )

    def test_mobility_age_clamped_to_valid_range(self) -> None:
        # Even with extreme inputs, output must stay within bounds
        extreme_bad = _session(
            avg_form_score=0.0,
            symmetry_score=0.0,
            max_depth_angle=180.0,
            per_rep_scores=[0.0, 0.0],
        )
        extreme_good = _session(
            avg_form_score=10.0,
            symmetry_score=1.0,
            max_depth_angle=10.0,
            per_rep_scores=[10.0, 10.0],
        )
        bad_result = compute_mobility_age(extreme_bad, _profile(40))
        good_result = compute_mobility_age(extreme_good, _profile(40))
        assert bad_result.mobility_age <= _AGE_CEILING
        assert good_result.mobility_age >= _AGE_FLOOR

    def test_trend_is_none_initially(self) -> None:
        result = compute_mobility_age(_session(), _profile(35))
        assert result.trend is None
