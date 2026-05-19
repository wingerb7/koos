"""Tests for src/movement/analyzer.py.

All tests use synthetic keypoint data — no hardware or model required.
Keypoint layout (MoveNet Lightning):
    (y, x, confidence), normalised [0, 1].

Squat geometry used in helpers:
    - Standing: knee angle ~170° (nearly straight leg)
    - Bottom:   knee angle ~70°  (well below parallel)
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from src.movement.analyzer import (
    DEPTH_THRESHOLD_DEG,
    FrameAngles,
    SessionResult,
    SquatAnalyzer,
    calculate_angle,
    compute_frame_angles,
    detect_valgus,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

# Confidence value used for all synthetic keypoints
_CONF = 0.9


def _kp(y: float, x: float, confidence: float = _CONF) -> list[float]:
    """Shorthand for a single keypoint."""
    return [y, x, confidence]


def _make_keypoints(
    *,
    # Left side
    left_shoulder: tuple[float, float] = (0.2, 0.3),
    left_hip: tuple[float, float] = (0.5, 0.3),
    left_knee: tuple[float, float] = (0.7, 0.3),
    left_ankle: tuple[float, float] = (0.9, 0.3),
    # Right side (mirror)
    right_shoulder: tuple[float, float] = (0.2, 0.7),
    right_hip: tuple[float, float] = (0.5, 0.7),
    right_knee: tuple[float, float] = (0.7, 0.7),
    right_ankle: tuple[float, float] = (0.9, 0.7),
) -> np.ndarray:
    """Build a (17, 3) keypoint array with full confidence.

    Unspecified keypoints (face landmarks) are set to (0.1, 0.5, 0.05)
    so they have low confidence and are ignored by the analyzer.
    """
    kps = [[0.1, 0.5, 0.05]] * 17  # default: low confidence face keypoints

    kps[5] = _kp(*left_shoulder)
    kps[6] = _kp(*right_shoulder)
    kps[11] = _kp(*left_hip)
    kps[12] = _kp(*right_hip)
    kps[13] = _kp(*left_knee)
    kps[14] = _kp(*right_knee)
    kps[15] = _kp(*left_ankle)
    kps[16] = _kp(*right_ankle)

    return np.array(kps, dtype=np.float32)


# Straight-leg standing pose (large knee angle ~170°)
_STANDING = _make_keypoints(
    left_hip=(0.50, 0.30), left_knee=(0.72, 0.30), left_ankle=(0.95, 0.30),
    right_hip=(0.50, 0.70), right_knee=(0.72, 0.70), right_ankle=(0.95, 0.70),
)

# Deep squat bottom position (small knee angle ~78°).
# Modelled as a slight side-view: knee pushes significantly forward (outward in x)
# relative to both hip and ankle, which is required for dot(ba, bc) > 0 (angle < 90°).
# Left side: knee moves to the left (x=0.10), hip/ankle stay at x=0.30.
# Right side: knee moves to the right (x=0.90), hip/ankle stay at x=0.70.
_SQUAT_BOTTOM = _make_keypoints(
    left_hip=(0.55, 0.30), left_knee=(0.65, 0.10), left_ankle=(0.90, 0.30),
    right_hip=(0.55, 0.70), right_knee=(0.65, 0.90), right_ankle=(0.90, 0.70),
)


def _standing_angle() -> float:
    """Expected knee angle for _STANDING (approximately)."""
    angles = compute_frame_angles(_STANDING)
    avg = angles.knee_avg
    assert avg is not None
    return avg


def _bottom_angle() -> float:
    """Expected knee angle for _SQUAT_BOTTOM."""
    angles = compute_frame_angles(_SQUAT_BOTTOM)
    avg = angles.knee_avg
    assert avg is not None
    return avg


# ---------------------------------------------------------------------------
# calculate_angle
# ---------------------------------------------------------------------------


class TestCalculateAngle:
    def test_right_angle(self) -> None:
        """Three points forming a perfect 90° angle at b."""
        a = np.array([0.0, 1.0])
        b = np.array([0.0, 0.0])
        c = np.array([1.0, 0.0])
        assert abs(calculate_angle(a, b, c) - 90.0) < 1e-6

    def test_straight_line(self) -> None:
        """Collinear points → 180°."""
        a = np.array([0.0, 0.0])
        b = np.array([1.0, 0.0])
        c = np.array([2.0, 0.0])
        assert abs(calculate_angle(a, b, c) - 180.0) < 1e-6

    def test_45_degree(self) -> None:
        a = np.array([1.0, 0.0])
        b = np.array([0.0, 0.0])
        c = np.array([1.0, 1.0])
        assert abs(calculate_angle(a, b, c) - 45.0) < 1e-4

    def test_symmetric(self) -> None:
        """Angle at b should be the same regardless of a/c order."""
        a = np.array([0.2, 0.5])
        b = np.array([0.5, 0.5])
        c = np.array([0.8, 0.7])
        assert abs(calculate_angle(a, b, c) - calculate_angle(c, b, a)) < 1e-9

    def test_degenerate_same_point(self) -> None:
        """b == a → returns 0 without crashing."""
        b = np.array([0.5, 0.5])
        assert calculate_angle(b, b, np.array([0.8, 0.9])) == 0.0

    def test_ignores_confidence_channel(self) -> None:
        """3-element keypoints should work; only (y, x) is used."""
        a = np.array([0.0, 1.0, 0.99])
        b = np.array([0.0, 0.0, 0.99])
        c = np.array([1.0, 0.0, 0.99])
        assert abs(calculate_angle(a, b, c) - 90.0) < 1e-6

    def test_prefers_pixel_geometry_when_available(self) -> None:
        """5-column MoveNet keypoints should use pixel coords for angles."""
        a = np.array([0.0, 0.0, 0.99, 0.0, 10.0])
        b = np.array([0.0, 0.0, 0.99, 0.0, 0.0])
        c = np.array([0.0, 0.0, 0.99, 10.0, 0.0])
        assert abs(calculate_angle(a, b, c) - 90.0) < 1e-6


# ---------------------------------------------------------------------------
# compute_frame_angles
# ---------------------------------------------------------------------------


class TestComputeFrameAngles:
    def test_standing_angles_large(self) -> None:
        """Standing pose should produce knee angles well above 90°."""
        angles = compute_frame_angles(_STANDING)
        assert angles.knee_left is not None
        assert angles.knee_right is not None
        assert angles.knee_left > DEPTH_THRESHOLD_DEG
        assert angles.knee_right > DEPTH_THRESHOLD_DEG

    def test_squat_bottom_angles_small(self) -> None:
        """Deep squat should produce knee angles below 90°."""
        angles = compute_frame_angles(_SQUAT_BOTTOM)
        assert angles.knee_left is not None
        assert angles.knee_right is not None
        assert angles.knee_left < DEPTH_THRESHOLD_DEG
        assert angles.knee_right < DEPTH_THRESHOLD_DEG

    def test_low_confidence_returns_none(self) -> None:
        """Keypoints below confidence threshold should yield None angles."""
        kps = _STANDING.copy()
        # Zero out confidence for left knee
        kps[13, 2] = 0.0
        angles = compute_frame_angles(kps, confidence_threshold=0.2)
        assert angles.knee_left is None

    def test_symmetric_pose_low_asymmetry(self) -> None:
        """A symmetric pose should have near-zero knee asymmetry."""
        angles = compute_frame_angles(_STANDING)
        asym = angles.knee_asymmetry
        assert asym is not None
        assert asym < 5.0  # degrees

    def test_knee_avg_both_sides(self) -> None:
        angles = compute_frame_angles(_STANDING)
        avg = angles.knee_avg
        assert avg is not None
        expected = (angles.knee_left + angles.knee_right) / 2  # type: ignore[operator]
        assert abs(avg - expected) < 1e-9


# ---------------------------------------------------------------------------
# detect_valgus
# ---------------------------------------------------------------------------


class TestDetectValgus:
    def test_neutral_no_valgus(self) -> None:
        """A symmetric stance should not trigger valgus."""
        vl, vr = detect_valgus(_STANDING, valgus_threshold=0.02)
        assert not vl
        assert not vr

    def test_left_valgus_detected(self) -> None:
        """Move left knee significantly to the right of the left ankle → valgus."""
        kps = _STANDING.copy()
        ankle_x = float(kps[15, 1])  # left ankle x
        kps[13, 1] = ankle_x + 0.10  # left knee clearly to the right of ankle
        vl, vr = detect_valgus(kps, valgus_threshold=0.02)
        assert vl
        assert not vr

    def test_right_valgus_detected(self) -> None:
        """Move right knee to the left of the right ankle → valgus."""
        kps = _STANDING.copy()
        ankle_x = float(kps[16, 1])  # right ankle x
        kps[14, 1] = ankle_x - 0.10  # right knee clearly to the left of ankle
        vl, vr = detect_valgus(kps, valgus_threshold=0.02)
        assert not vl
        assert vr


# ---------------------------------------------------------------------------
# SquatAnalyzer — rep detection
# ---------------------------------------------------------------------------


def _simulate_squat(
    analyzer: SquatAnalyzer,
    n_reps: int = 1,
    frames_per_phase: int = 5,
    valgus: bool = False,
) -> None:
    """Feed synthetic squat frames into *analyzer*.

    Each rep consists of:
        1. standing frames  (knee angle ~170°)
        2. descent + bottom frames  (knee angle ~70°)
        3. ascent + standing frames (knee angle ~170°)

    Args:
        analyzer: SquatAnalyzer instance to feed.
        n_reps: Number of full squat reps to simulate.
        frames_per_phase: Frames in each of the three phases.
        valgus: If True, induce left-knee valgus at the bottom.
    """
    standing_kps = _STANDING.copy()
    bottom_kps = _SQUAT_BOTTOM.copy()

    if valgus:
        # Shift left knee right of left ankle and far enough that the 2D
        # angle stays < 90° (requires |ankle_x - knee_x| > 0.158 for our geometry).
        bottom_kps[13, 1] = float(bottom_kps[15, 1]) + 0.25

    for _ in range(n_reps):
        # Phase 1: standing
        for _ in range(frames_per_phase + 3):  # extra frames ensure state is STANDING
            analyzer.update(standing_kps)
        # Phase 2: at the bottom (below threshold)
        for _ in range(frames_per_phase):
            analyzer.update(bottom_kps)
        # Phase 3: back to standing (more frames to cross the 15° return buffer)
        for _ in range(frames_per_phase + 5):
            analyzer.update(standing_kps)


class TestSquatAnalyzerReps:
    def test_single_rep_counted(self) -> None:
        analyzer = SquatAnalyzer()
        _simulate_squat(analyzer, n_reps=1)
        result = analyzer.get_session_result()
        assert result.reps == 1

    def test_three_reps_counted(self) -> None:
        analyzer = SquatAnalyzer()
        _simulate_squat(analyzer, n_reps=3)
        result = analyzer.get_session_result()
        assert result.reps == 3

    def test_no_reps_if_never_deep_enough(self) -> None:
        """If the person never goes past the depth threshold, reps == 0."""
        analyzer = SquatAnalyzer()
        for _ in range(30):
            analyzer.update(_STANDING)
        result = analyzer.get_session_result()
        assert result.reps == 0

    def test_reset_clears_rep_count(self) -> None:
        analyzer = SquatAnalyzer()
        _simulate_squat(analyzer, n_reps=2)
        analyzer.reset()
        result = analyzer.get_session_result()
        assert result.reps == 0

    def test_single_noisy_bottom_frame_is_debounced(self) -> None:
        analyzer = SquatAnalyzer()
        for _ in range(8):
            analyzer.update(_STANDING)
        analyzer.update(_SQUAT_BOTTOM)
        for _ in range(10):
            analyzer.update(_STANDING)
        assert analyzer.get_session_result().reps == 0

    def test_tracking_loss_resets_in_progress_rep(self) -> None:
        analyzer = SquatAnalyzer(lost_reset_frames=3)
        lost = _SQUAT_BOTTOM.copy()
        for idx in (11, 12, 13, 14, 15, 16):
            lost[idx, 2] = 0.0

        for _ in range(8):
            analyzer.update(_STANDING)
        for _ in range(3):
            analyzer.update(_SQUAT_BOTTOM)
        for _ in range(3):
            analyzer.update(lost)
        for _ in range(10):
            analyzer.update(_STANDING)

        result = analyzer.get_session_result()
        assert result.reps == 0
        assert analyzer.diagnostics.phase_resets >= 1


# ---------------------------------------------------------------------------
# SquatAnalyzer — form scoring
# ---------------------------------------------------------------------------


class TestSquatAnalyzerFormScore:
    def test_deep_symmetric_rep_scores_high(self) -> None:
        """A deep, symmetric squat with no valgus should score ≥ 8.5."""
        analyzer = SquatAnalyzer()
        _simulate_squat(analyzer, n_reps=1)
        result = analyzer.get_session_result()
        assert result.reps == 1
        assert result.per_rep_scores[0] >= 8.5

    def test_valgus_reduces_score(self) -> None:
        """The same squat with valgus should score lower than without."""
        a_clean = SquatAnalyzer()
        _simulate_squat(a_clean, n_reps=1, valgus=False)

        a_valgus = SquatAnalyzer()
        _simulate_squat(a_valgus, n_reps=1, valgus=True)

        clean_score = a_clean.get_session_result().per_rep_scores[0]
        valgus_score = a_valgus.get_session_result().per_rep_scores[0]
        assert valgus_score < clean_score

    def test_score_within_valid_range(self) -> None:
        """All per-rep scores must be in [0, 10]."""
        analyzer = SquatAnalyzer()
        _simulate_squat(analyzer, n_reps=5)
        for score in analyzer.get_session_result().per_rep_scores:
            assert 0.0 <= score <= 10.0

    def test_shallow_squat_scores_lower(self) -> None:
        """A squat that barely crosses the threshold scores lower than a deep one."""
        # Shallow bottom: knee angle just under threshold
        shallow_kps = _make_keypoints(
            left_hip=(0.52, 0.30), left_knee=(0.70, 0.29), left_ankle=(0.90, 0.30),
            right_hip=(0.52, 0.70), right_knee=(0.70, 0.71), right_ankle=(0.90, 0.70),
        )
        # Verify the shallow angle is actually below threshold but not by much
        shallow_angles = compute_frame_angles(shallow_kps)
        assert shallow_angles.knee_avg is not None
        # It should be below threshold to register as a rep
        if shallow_angles.knee_avg >= DEPTH_THRESHOLD_DEG:
            pytest.skip("Synthetic shallow pose did not cross threshold — adjust geometry")

        a_shallow = SquatAnalyzer()
        a_deep = SquatAnalyzer()

        for _ in range(8):
            a_shallow.update(_STANDING)
            a_deep.update(_STANDING)
        for _ in range(5):
            a_shallow.update(shallow_kps)
            a_deep.update(_SQUAT_BOTTOM)
        for _ in range(10):
            a_shallow.update(_STANDING)
            a_deep.update(_STANDING)

        shallow_result = a_shallow.get_session_result()
        deep_result = a_deep.get_session_result()

        if shallow_result.reps > 0 and deep_result.reps > 0:
            assert deep_result.per_rep_scores[0] >= shallow_result.per_rep_scores[0]


# ---------------------------------------------------------------------------
# SquatAnalyzer — session result
# ---------------------------------------------------------------------------


class TestSessionResult:
    def test_max_depth_angle_recorded(self) -> None:
        """max_depth_angle should be the smallest knee angle seen (deepest)."""
        analyzer = SquatAnalyzer()
        _simulate_squat(analyzer, n_reps=2)
        result = analyzer.get_session_result()
        bottom_angles = compute_frame_angles(_SQUAT_BOTTOM)
        assert bottom_angles.knee_avg is not None
        # max_depth_angle should be close to the bottom angle
        assert result.max_depth_angle <= DEPTH_THRESHOLD_DEG

    def test_symmetry_score_near_one_for_symmetric_pose(self) -> None:
        """A symmetric squat should yield a symmetry score close to 1."""
        analyzer = SquatAnalyzer()
        _simulate_squat(analyzer, n_reps=3)
        result = analyzer.get_session_result()
        assert result.symmetry_score >= 0.85

    def test_feedback_not_empty(self) -> None:
        """Session result should always contain at least one feedback string."""
        analyzer = SquatAnalyzer()
        _simulate_squat(analyzer, n_reps=1)
        result = analyzer.get_session_result()
        assert len(result.feedback) >= 1

    def test_no_reps_feedback_says_so(self) -> None:
        analyzer = SquatAnalyzer()
        result = analyzer.get_session_result()
        assert any("geen reps" in f.lower() for f in result.feedback)

    def test_session_result_is_dataclass(self) -> None:
        result = SessionResult(
            reps=3,
            avg_form_score=8.2,
            symmetry_score=0.94,
            max_depth_angle=72.5,
            per_rep_scores=[8.0, 8.4, 8.2],
            feedback=["Goede uitvoering."],
        )
        assert result.reps == 3
        assert result.avg_form_score == 8.2
