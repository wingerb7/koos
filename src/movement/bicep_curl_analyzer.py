"""Bicep curl analyzer for lightweight KOOS desk testing.

Uses only MoveNet shoulder, elbow, and wrist keypoints.  The goal is quick
iteration with upper-body camera framing, not clinical-grade scoring.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto

import numpy as np
import numpy.typing as npt

from src.movement.analyzer import (
    AnalyzerDiagnostics,
    KP_LEFT_ELBOW,
    KP_LEFT_SHOULDER,
    KP_LEFT_WRIST,
    KP_RIGHT_ELBOW,
    KP_RIGHT_SHOULDER,
    KP_RIGHT_WRIST,
    SessionResult,
    calculate_angle,
)

EXTENDED_THRESHOLD_DEG = 145.0
CURLED_THRESHOLD_DEG = 60.0
MIN_GOOD_ROM_DEG = 85.0


@dataclass
class CurlFrameState:
    """Per-frame curl state for live display."""

    elbow_left: float | None
    elbow_right: float | None
    active_arm: str | None
    elbow_angle: float | None
    range_of_motion: float
    form_score: float
    warning: str | None = None


class _CurlPhase(Enum):
    WAITING_EXTENDED = auto()
    EXTENDED = auto()
    CURLED = auto()


def _extract(
    keypoints: npt.NDArray[np.float32],
    index: int,
) -> npt.NDArray[np.float32]:
    return keypoints[index]


def _valid(kp: npt.NDArray[np.float32], threshold: float) -> bool:
    return float(kp[2]) >= threshold


def calculate_elbow_angle(
    shoulder: npt.ArrayLike,
    elbow: npt.ArrayLike,
    wrist: npt.ArrayLike,
) -> float:
    """Return elbow angle in degrees using shoulder-elbow-wrist geometry."""
    return calculate_angle(shoulder, elbow, wrist)


def compute_elbow_angles(
    keypoints: npt.NDArray[np.float32],
    confidence_threshold: float = 0.2,
) -> tuple[float | None, float | None]:
    """Compute left and right elbow angles when keypoints are confident enough."""

    def _ok(*indices: int) -> bool:
        return all(_valid(_extract(keypoints, idx), confidence_threshold) for idx in indices)

    left: float | None = None
    if _ok(KP_LEFT_SHOULDER, KP_LEFT_ELBOW, KP_LEFT_WRIST):
        left = calculate_elbow_angle(
            _extract(keypoints, KP_LEFT_SHOULDER),
            _extract(keypoints, KP_LEFT_ELBOW),
            _extract(keypoints, KP_LEFT_WRIST),
        )

    right: float | None = None
    if _ok(KP_RIGHT_SHOULDER, KP_RIGHT_ELBOW, KP_RIGHT_WRIST):
        right = calculate_elbow_angle(
            _extract(keypoints, KP_RIGHT_SHOULDER),
            _extract(keypoints, KP_RIGHT_ELBOW),
            _extract(keypoints, KP_RIGHT_WRIST),
        )

    return left, right


def _arm_confidence(
    keypoints: npt.NDArray[np.float32],
    side: str,
    confidence_threshold: float,
) -> float | None:
    if side == "left":
        indices = (KP_LEFT_SHOULDER, KP_LEFT_ELBOW, KP_LEFT_WRIST)
    else:
        indices = (KP_RIGHT_SHOULDER, KP_RIGHT_ELBOW, KP_RIGHT_WRIST)

    confidences = [float(_extract(keypoints, idx)[2]) for idx in indices]
    if any(conf < confidence_threshold for conf in confidences):
        return None
    return float(np.mean(confidences))


def _best_visible_arm(
    keypoints: npt.NDArray[np.float32],
    left_angle: float | None,
    right_angle: float | None,
    confidence_threshold: float,
) -> tuple[str | None, float | None]:
    left_conf = _arm_confidence(keypoints, "left", confidence_threshold)
    right_conf = _arm_confidence(keypoints, "right", confidence_threshold)

    candidates: list[tuple[str, float, float]] = []
    if left_angle is not None and left_conf is not None:
        candidates.append(("left", left_angle, left_conf))
    if right_angle is not None and right_conf is not None:
        candidates.append(("right", right_angle, right_conf))

    if not candidates:
        return None, None

    side, angle, _ = max(candidates, key=lambda item: item[2])
    return side, angle


def _score_curl_rep(min_angle: float, max_angle: float) -> float:
    rom = max_angle - min_angle
    score = 10.0

    if max_angle < EXTENDED_THRESHOLD_DEG:
        score -= (EXTENDED_THRESHOLD_DEG - max_angle) * 0.08
    if min_angle > CURLED_THRESHOLD_DEG:
        score -= (min_angle - CURLED_THRESHOLD_DEG) * 0.10
    if rom < MIN_GOOD_ROM_DEG:
        score -= (MIN_GOOD_ROM_DEG - rom) * 0.08

    return float(max(0.0, min(10.0, score)))


class BicepCurlAnalyzer:
    """Real-time bicep curl rep detection from MoveNet arm keypoints."""

    def __init__(
        self,
        confidence_threshold: float = 0.2,
        extended_threshold: float = EXTENDED_THRESHOLD_DEG,
        curled_threshold: float = CURLED_THRESHOLD_DEG,
        min_extended_frames: int = 2,
        min_curled_frames: int = 2,
        lost_reset_frames: int = 5,
    ) -> None:
        self._confidence_threshold = confidence_threshold
        self._extended_threshold = extended_threshold
        self._curled_threshold = curled_threshold
        self._min_extended_frames = max(1, min_extended_frames)
        self._min_curled_frames = max(1, min_curled_frames)
        self._lost_reset_frames = max(1, lost_reset_frames)

        self._phase = _CurlPhase.WAITING_EXTENDED
        self._extended_count = 0
        self._curled_count = 0
        self._consecutive_lost_frames = 0

        self._rep_min_angle = 180.0
        self._rep_max_angle = 0.0
        self._session_min_angle = 180.0
        self._session_max_angle = 0.0
        self._per_rep_scores: list[float] = []
        self._active_arm_counts = {"left": 0, "right": 0}
        self._partial_warning_seen = False
        self._tracking_warning_seen = False

        self.current_state = CurlFrameState(
            elbow_left=None,
            elbow_right=None,
            active_arm=None,
            elbow_angle=None,
            range_of_motion=0.0,
            form_score=0.0,
            warning=None,
        )
        self.diagnostics = AnalyzerDiagnostics()

    def update(self, keypoints: npt.NDArray[np.float32]) -> None:
        """Process one MoveNet frame."""
        self.diagnostics.frames_processed += 1

        left_angle, right_angle = compute_elbow_angles(keypoints, self._confidence_threshold)
        active_arm, angle = _best_visible_arm(
            keypoints, left_angle, right_angle, self._confidence_threshold
        )

        if angle is None or active_arm is None:
            self.diagnostics.low_confidence_frames += 1
            self.diagnostics.skipped_frames += 1
            self.diagnostics.lost_tracking_frames += 1
            self._tracking_warning_seen = True
            self._consecutive_lost_frames += 1
            if self._consecutive_lost_frames >= self._lost_reset_frames:
                self._reset_phase_only()
                self.diagnostics.phase_resets += 1
            self.current_state = CurlFrameState(
                elbow_left=left_angle,
                elbow_right=right_angle,
                active_arm=None,
                elbow_angle=None,
                range_of_motion=self.range_of_motion,
                form_score=self.current_form_score,
                warning="Poor wrist/elbow/shoulder tracking",
            )
            return

        self._consecutive_lost_frames = 0
        self._active_arm_counts[active_arm] += 1
        self._session_min_angle = min(self._session_min_angle, angle)
        self._session_max_angle = max(self._session_max_angle, angle)
        self._tick(angle)

        warning = None
        if self._phase != _CurlPhase.WAITING_EXTENDED and self.current_rep_rom < MIN_GOOD_ROM_DEG:
            warning = "Partial curl range"
            self._partial_warning_seen = True

        self.current_state = CurlFrameState(
            elbow_left=left_angle,
            elbow_right=right_angle,
            active_arm=active_arm,
            elbow_angle=angle,
            range_of_motion=self.range_of_motion,
            form_score=self.current_form_score,
            warning=warning,
        )

    def get_session_result(self) -> SessionResult:
        """Return a SessionResult compatible with the existing KOOS pipeline."""
        reps = len(self._per_rep_scores)
        avg_form = float(np.mean(self._per_rep_scores)) if self._per_rep_scores else 0.0
        feedback = self._generate_feedback(reps, avg_form)
        min_angle = self._session_min_angle if self._session_min_angle < 180.0 else 0.0

        return SessionResult(
            reps=reps,
            avg_form_score=round(avg_form, 2),
            symmetry_score=1.0,
            max_depth_angle=round(min_angle, 1),
            per_rep_scores=[round(score, 2) for score in self._per_rep_scores],
            feedback=feedback,
        )

    def reset(self) -> None:
        """Reset all state for a new session."""
        self.__init__(
            confidence_threshold=self._confidence_threshold,
            extended_threshold=self._extended_threshold,
            curled_threshold=self._curled_threshold,
            min_extended_frames=self._min_extended_frames,
            min_curled_frames=self._min_curled_frames,
            lost_reset_frames=self._lost_reset_frames,
        )

    @property
    def rep_count(self) -> int:
        return len(self._per_rep_scores)

    @property
    def last_form_score(self) -> float | None:
        return self._per_rep_scores[-1] if self._per_rep_scores else None

    @property
    def range_of_motion(self) -> float:
        if self._session_max_angle <= 0.0 or self._session_min_angle >= 180.0:
            return 0.0
        return max(0.0, self._session_max_angle - self._session_min_angle)

    @property
    def current_rep_rom(self) -> float:
        if self._rep_max_angle <= 0.0 or self._rep_min_angle >= 180.0:
            return 0.0
        return max(0.0, self._rep_max_angle - self._rep_min_angle)

    @property
    def current_form_score(self) -> float:
        if self.current_rep_rom <= 0.0:
            return self.last_form_score or 0.0
        return round(_score_curl_rep(self._rep_min_angle, self._rep_max_angle), 1)

    @property
    def active_arm(self) -> str | None:
        if not any(self._active_arm_counts.values()):
            return self.current_state.active_arm
        return max(self._active_arm_counts.items(), key=lambda item: item[1])[0]

    def _tick(self, angle: float) -> None:
        self._rep_min_angle = min(self._rep_min_angle, angle)
        self._rep_max_angle = max(self._rep_max_angle, angle)

        if self._phase == _CurlPhase.WAITING_EXTENDED:
            if angle > self._extended_threshold:
                self._extended_count += 1
                if self._extended_count >= self._min_extended_frames:
                    self._phase = _CurlPhase.EXTENDED
                    self._reset_rep_range(angle)
            else:
                self._extended_count = 0

        elif self._phase == _CurlPhase.EXTENDED:
            if angle < self._curled_threshold:
                self._curled_count += 1
                if self._curled_count >= self._min_curled_frames:
                    self._phase = _CurlPhase.CURLED
                    self._extended_count = 0
            else:
                self._curled_count = 0

        elif self._phase == _CurlPhase.CURLED:
            if angle > self._extended_threshold:
                self._extended_count += 1
                if self._extended_count >= self._min_extended_frames:
                    self._complete_rep()
                    self._phase = _CurlPhase.EXTENDED
                    self._reset_rep_range(angle)
                    self._curled_count = 0
            else:
                self._extended_count = 0

    def _complete_rep(self) -> None:
        self._per_rep_scores.append(_score_curl_rep(self._rep_min_angle, self._rep_max_angle))

    def _reset_rep_range(self, angle: float) -> None:
        self._rep_min_angle = angle
        self._rep_max_angle = angle

    def _reset_phase_only(self) -> None:
        self._phase = _CurlPhase.WAITING_EXTENDED
        self._extended_count = 0
        self._curled_count = 0
        self._consecutive_lost_frames = 0
        self._rep_min_angle = 180.0
        self._rep_max_angle = 0.0

    def _generate_feedback(self, reps: int, avg_form: float) -> list[str]:
        feedback: list[str] = []

        if reps == 0:
            feedback.append("No full bicep curl reps detected.")
            partial_motion = (
                self.range_of_motion > 15.0
                and self._session_min_angle > self._curled_threshold
            )
            if partial_motion or (self.range_of_motion > 0 and self.range_of_motion < MIN_GOOD_ROM_DEG):
                feedback.append("Partial curl detected: use a larger range of motion.")
            if self._tracking_warning_seen:
                feedback.append("Wrist/elbow/shoulder tracking was poor.")
            return feedback

        if self.range_of_motion < MIN_GOOD_ROM_DEG:
            feedback.append("Partial curl detected: use a larger range of motion.")
        if self._tracking_warning_seen:
            feedback.append("Wrist/elbow/shoulder tracking was poor during the set.")
        if avg_form >= 8.0:
            feedback.append("Good curl range for desk testing.")
        elif avg_form < 6.0:
            feedback.append("Curl form score is low; slow down and complete the range.")

        return feedback
