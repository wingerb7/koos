"""Tests for src/movement/bicep_curl_analyzer.py."""

from __future__ import annotations

import numpy as np

from src.movement.bicep_curl_analyzer import (
    BicepCurlAnalyzer,
    calculate_elbow_angle,
    compute_elbow_angles,
)

_CONF = 0.9


def _kp(y: float, x: float, confidence: float = _CONF) -> list[float]:
    return [y, x, confidence]


def _make_keypoints(
    *,
    shoulder: tuple[float, float] = (0.30, 0.50),
    elbow: tuple[float, float] = (0.50, 0.50),
    wrist: tuple[float, float] = (0.70, 0.50),
    side: str = "left",
    confidence: float = _CONF,
) -> np.ndarray:
    kps = [[0.1, 0.5, 0.05] for _ in range(17)]
    if side == "left":
        kps[5] = _kp(*shoulder, confidence)
        kps[7] = _kp(*elbow, confidence)
        kps[9] = _kp(*wrist, confidence)
    else:
        kps[6] = _kp(*shoulder, confidence)
        kps[8] = _kp(*elbow, confidence)
        kps[10] = _kp(*wrist, confidence)
    return np.array(kps, dtype=np.float32)


_EXTENDED = _make_keypoints(wrist=(0.72, 0.50))
_CURLED = _make_keypoints(wrist=(0.35, 0.62))
_PARTIAL = _make_keypoints(wrist=(0.50, 0.70))


def _feed(analyzer: BicepCurlAnalyzer, keypoints: np.ndarray, frames: int) -> None:
    for _ in range(frames):
        analyzer.update(keypoints)


def test_elbow_angle_calculation() -> None:
    shoulder = np.array([0.30, 0.50, _CONF])
    elbow = np.array([0.50, 0.50, _CONF])
    wrist = np.array([0.70, 0.50, _CONF])
    assert abs(calculate_elbow_angle(shoulder, elbow, wrist) - 180.0) < 1e-6

    left, right = compute_elbow_angles(_CURLED)
    assert left is not None
    assert left < 60.0
    assert right is None


def test_full_rep_sequence_counted() -> None:
    analyzer = BicepCurlAnalyzer()
    _feed(analyzer, _EXTENDED, 4)
    _feed(analyzer, _CURLED, 4)
    _feed(analyzer, _EXTENDED, 4)

    result = analyzer.get_session_result()
    assert result.reps == 1
    assert result.avg_form_score > 8.0


def test_partial_curl_not_counted() -> None:
    analyzer = BicepCurlAnalyzer()
    _feed(analyzer, _EXTENDED, 4)
    _feed(analyzer, _PARTIAL, 8)
    _feed(analyzer, _EXTENDED, 4)

    result = analyzer.get_session_result()
    assert result.reps == 0
    assert any("partial" in item.lower() for item in result.feedback)


def test_low_confidence_frames_skipped() -> None:
    analyzer = BicepCurlAnalyzer(lost_reset_frames=3)
    low_conf = _make_keypoints(confidence=0.05)

    _feed(analyzer, low_conf, 5)

    assert analyzer.rep_count == 0
    assert analyzer.diagnostics.skipped_frames == 5
    assert analyzer.diagnostics.low_confidence_frames == 5
    assert analyzer.diagnostics.phase_resets >= 1


def test_no_double_counting_from_noisy_frames() -> None:
    analyzer = BicepCurlAnalyzer()

    _feed(analyzer, _EXTENDED, 4)
    _feed(analyzer, _CURLED, 4)
    for _ in range(6):
        analyzer.update(_EXTENDED)
        analyzer.update(_make_keypoints(wrist=(0.68, 0.51)))
    _feed(analyzer, _EXTENDED, 4)

    assert analyzer.get_session_result().reps == 1
