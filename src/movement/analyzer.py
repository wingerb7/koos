"""Squat movement analyzer — core KOOS IP.

Pipeline:
    keypoints (17, 3) per frame
        → joint angles (knee, hip left/right)
        → rep detection via angle threshold crossing
        → form scoring per rep (depth, symmetry, valgus)
        → SessionResult with human feedback

All computation is pure numpy — no hardware required.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum, auto

import numpy as np
import numpy.typing as npt

# ---------------------------------------------------------------------------
# Keypoint indices (MoveNet Lightning ordering)
# ---------------------------------------------------------------------------

KP_NOSE = 0
KP_LEFT_EYE = 1
KP_RIGHT_EYE = 2
KP_LEFT_EAR = 3
KP_RIGHT_EAR = 4
KP_LEFT_SHOULDER = 5
KP_RIGHT_SHOULDER = 6
KP_LEFT_ELBOW = 7
KP_RIGHT_ELBOW = 8
KP_LEFT_WRIST = 9
KP_RIGHT_WRIST = 10
KP_LEFT_HIP = 11
KP_RIGHT_HIP = 12
KP_LEFT_KNEE = 13
KP_RIGHT_KNEE = 14
KP_LEFT_ANKLE = 15
KP_RIGHT_ANKLE = 16

# ---------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------


def calculate_angle(
    a: npt.ArrayLike,
    b: npt.ArrayLike,
    c: npt.ArrayLike,
) -> float:
    """Compute the angle (in degrees) at joint *b* formed by points a–b–c.

    Uses the dot-product formula on vectors b→a and b→c so the result is
    always in [0°, 180°] regardless of the coordinate system orientation.

    Args:
        a: Proximal point, e.g. hip.  Shape (2,) or (3,) — only (y, x) used.
        b: The joint whose angle we want, e.g. knee.
        c: Distal point, e.g. ankle.

    Returns:
        Angle in degrees at point *b*.
    """
    def _geometry_point(point: npt.ArrayLike) -> npt.NDArray[np.float64]:
        arr = np.asarray(point, dtype=float)
        # MoveNet returns display coords in columns 0-2 and pixel coords in
        # columns 3-4. Pixel coords preserve camera aspect ratio for angles.
        if arr.shape[0] >= 5:
            return arr[3:5]
        return arr[:2]

    a = _geometry_point(a)
    b = _geometry_point(b)
    c = _geometry_point(c)

    ba = a - b
    bc = c - b

    norm_ba = np.linalg.norm(ba)
    norm_bc = np.linalg.norm(bc)

    if norm_ba < 1e-9 or norm_bc < 1e-9:
        return 0.0

    cos_angle = np.clip(np.dot(ba, bc) / (norm_ba * norm_bc), -1.0, 1.0)
    return float(math.degrees(math.acos(cos_angle)))


def _extract(
    keypoints: npt.NDArray[np.float32],
    index: int,
) -> npt.NDArray[np.float32]:
    """Return (y, x, confidence) for a single keypoint."""
    return keypoints[index]


def _valid(kp: npt.NDArray[np.float32], threshold: float = 0.2) -> bool:
    """True when the keypoint confidence exceeds *threshold*."""
    return float(kp[2]) >= threshold


def _required_squat_keypoints_valid(
    keypoints: npt.NDArray[np.float32],
    threshold: float,
) -> bool:
    """Return True when all lower-body points needed for squat tracking exist."""
    required = (
        KP_LEFT_HIP, KP_RIGHT_HIP,
        KP_LEFT_KNEE, KP_RIGHT_KNEE,
        KP_LEFT_ANKLE, KP_RIGHT_ANKLE,
    )
    return all(_valid(_extract(keypoints, idx), threshold) for idx in required)


# ---------------------------------------------------------------------------
# Per-frame angle snapshot
# ---------------------------------------------------------------------------


@dataclass
class FrameAngles:
    """Joint angles extracted from a single frame.

    All values are in degrees. ``None`` means the keypoint confidence was
    too low to compute a reliable angle.
    """

    knee_left: float | None
    knee_right: float | None
    hip_left: float | None
    hip_right: float | None

    @property
    def knee_avg(self) -> float | None:
        """Average knee angle across both sides (if both are available)."""
        angles = [a for a in (self.knee_left, self.knee_right) if a is not None]
        return float(np.mean(angles)) if angles else None

    @property
    def knee_asymmetry(self) -> float | None:
        """Absolute difference between left and right knee angles."""
        if self.knee_left is None or self.knee_right is None:
            return None
        return abs(self.knee_left - self.knee_right)


def compute_frame_angles(
    keypoints: npt.NDArray[np.float32],
    confidence_threshold: float = 0.2,
) -> FrameAngles:
    """Derive squat-relevant joint angles from a (17, 3) keypoint array.

    Args:
        keypoints: Array of shape (17, 3) with normalised (y, x, confidence).
        confidence_threshold: Minimum confidence to treat a keypoint as valid.

    Returns:
        :class:`FrameAngles` for this frame.
    """
    def _kp(idx: int) -> npt.NDArray[np.float32]:
        return _extract(keypoints, idx)

    def _ok(*indices: int) -> bool:
        return all(_valid(_kp(i), confidence_threshold) for i in indices)

    # Left knee: hip(11) → knee(13) → ankle(15)
    knee_left: float | None = None
    if _ok(KP_LEFT_HIP, KP_LEFT_KNEE, KP_LEFT_ANKLE):
        knee_left = calculate_angle(
            _kp(KP_LEFT_HIP), _kp(KP_LEFT_KNEE), _kp(KP_LEFT_ANKLE)
        )

    # Right knee: hip(12) → knee(14) → ankle(16)
    knee_right: float | None = None
    if _ok(KP_RIGHT_HIP, KP_RIGHT_KNEE, KP_RIGHT_ANKLE):
        knee_right = calculate_angle(
            _kp(KP_RIGHT_HIP), _kp(KP_RIGHT_KNEE), _kp(KP_RIGHT_ANKLE)
        )

    # Left hip: shoulder(5) → hip(11) → knee(13)
    hip_left: float | None = None
    if _ok(KP_LEFT_SHOULDER, KP_LEFT_HIP, KP_LEFT_KNEE):
        hip_left = calculate_angle(
            _kp(KP_LEFT_SHOULDER), _kp(KP_LEFT_HIP), _kp(KP_LEFT_KNEE)
        )

    # Right hip: shoulder(6) → hip(12) → knee(14)
    hip_right: float | None = None
    if _ok(KP_RIGHT_SHOULDER, KP_RIGHT_HIP, KP_RIGHT_KNEE):
        hip_right = calculate_angle(
            _kp(KP_RIGHT_SHOULDER), _kp(KP_RIGHT_HIP), _kp(KP_RIGHT_KNEE)
        )

    return FrameAngles(
        knee_left=knee_left,
        knee_right=knee_right,
        hip_left=hip_left,
        hip_right=hip_right,
    )


# ---------------------------------------------------------------------------
# Valgus detection
# ---------------------------------------------------------------------------


def detect_valgus(
    keypoints: npt.NDArray[np.float32],
    confidence_threshold: float = 0.2,
    valgus_threshold: float = 0.02,
) -> tuple[bool, bool]:
    """Detect knee valgus (knees caving inward) for left and right sides.

    Valgus is approximated by checking whether the knee's *x* coordinate
    has moved medially past the ankle's *x* coordinate beyond a tolerance.
    MoveNet returns normalised (y, x), so x increases to the right.

    Args:
        keypoints: (17, 3) array.
        confidence_threshold: Minimum confidence for a keypoint.
        valgus_threshold: Normalised x-distance threshold; tune per use-case.

    Returns:
        ``(left_valgus, right_valgus)`` booleans.
    """
    def _kp(idx: int) -> npt.NDArray[np.float32]:
        return _extract(keypoints, idx)

    def _ok(*indices: int) -> bool:
        return all(_valid(_kp(i), confidence_threshold) for i in indices)

    left_valgus = False
    if _ok(KP_LEFT_KNEE, KP_LEFT_ANKLE):
        # Left knee should stay left (lower x) of left ankle in a neutral squat.
        # Valgus → knee x > ankle x (knee drifts toward midline = right).
        knee_x = float(_kp(KP_LEFT_KNEE)[1])
        ankle_x = float(_kp(KP_LEFT_ANKLE)[1])
        left_valgus = (knee_x - ankle_x) > valgus_threshold

    right_valgus = False
    if _ok(KP_RIGHT_KNEE, KP_RIGHT_ANKLE):
        # Right knee should stay right (higher x) of right ankle.
        # Valgus → knee x < ankle x (knee drifts toward midline = left).
        knee_x = float(_kp(KP_RIGHT_KNEE)[1])
        ankle_x = float(_kp(KP_RIGHT_ANKLE)[1])
        right_valgus = (ankle_x - knee_x) > valgus_threshold

    return left_valgus, right_valgus


# ---------------------------------------------------------------------------
# Rep detection state machine
# ---------------------------------------------------------------------------


class _RepPhase(Enum):
    STANDING = auto()   # above threshold, waiting for descent
    DESCENDING = auto() # passed threshold, tracking depth
    ASCENDING = auto()  # started to come back up


# ---------------------------------------------------------------------------
# Form scoring
# ---------------------------------------------------------------------------

# Knee angle at which we consider the squat "deep enough" (parallel = 90°)
DEPTH_THRESHOLD_DEG: float = 90.0

# Penalty constants (tunable)
_PENALTY_DEPTH_PER_DEG: float = 0.15   # per degree above threshold
_PENALTY_ASYMMETRY_PER_DEG: float = 0.2  # per degree of L/R difference > 10°
_ASYMMETRY_FREE_ZONE_DEG: float = 10.0  # no penalty below this
_PENALTY_VALGUS: float = 1.5            # flat penalty per leg with valgus


def _score_rep(
    min_knee_angle: float,
    asymmetry: float | None,
    valgus_left: bool,
    valgus_right: bool,
) -> float:
    """Compute a form score (0–10) for a single squat rep.

    Args:
        min_knee_angle: Deepest knee angle reached during the rep (degrees).
            Smaller = deeper.
        asymmetry: Absolute L/R knee angle difference at deepest point.
        valgus_left: Whether left-knee valgus was detected.
        valgus_right: Whether right-knee valgus was detected.

    Returns:
        Score in [0.0, 10.0].
    """
    score = 10.0

    # 1. Depth penalty: every degree the knee didn't reach past 90° costs points
    if min_knee_angle > DEPTH_THRESHOLD_DEG:
        score -= (min_knee_angle - DEPTH_THRESHOLD_DEG) * _PENALTY_DEPTH_PER_DEG

    # 2. Asymmetry penalty: tolerance of ±10° before deducting
    if asymmetry is not None and asymmetry > _ASYMMETRY_FREE_ZONE_DEG:
        score -= (asymmetry - _ASYMMETRY_FREE_ZONE_DEG) * _PENALTY_ASYMMETRY_PER_DEG

    # 3. Valgus penalty: flat deduction per affected side
    if valgus_left:
        score -= _PENALTY_VALGUS
    if valgus_right:
        score -= _PENALTY_VALGUS

    return float(max(0.0, min(10.0, score)))


# ---------------------------------------------------------------------------
# Feedback generation
# ---------------------------------------------------------------------------


def _generate_feedback(
    avg_form: float,
    avg_depth: float,
    avg_asymmetry: float | None,
    valgus_count: int,
    rep_count: int,
) -> list[str]:
    """Produce human-readable Dutch feedback strings from session statistics.

    Args:
        avg_form: Average form score across all reps.
        avg_depth: Average minimum knee angle (lower = deeper).
        avg_asymmetry: Average L/R knee asymmetry, or None if unavailable.
        valgus_count: Number of reps where valgus was detected.
        rep_count: Total reps performed.

    Returns:
        List of feedback strings (may be empty if form is perfect).
    """
    feedback: list[str] = []

    if rep_count == 0:
        feedback.append("Geen reps gedetecteerd.")
        return feedback

    if avg_depth > DEPTH_THRESHOLD_DEG + 15:
        feedback.append("Ga dieper: probeer parallel te komen (kniehoek < 90°).")
    elif avg_depth > DEPTH_THRESHOLD_DEG:
        feedback.append("Net niet diep genoeg — zak iets verder door je knieën.")

    if avg_asymmetry is not None and avg_asymmetry > _ASYMMETRY_FREE_ZONE_DEG:
        feedback.append(
            f"Asymmetrie gedetecteerd ({avg_asymmetry:.0f}° verschil L/R) — "
            "check of je gewicht gelijk verdeeld is."
        )

    if valgus_count > rep_count // 2:
        feedback.append(
            "Knieën vallen naar binnen (valgus) — duw je knieën actief naar buiten."
        )

    if avg_form >= 9.0:
        feedback.append("Uitstekende techniek, ga zo door!")
    elif avg_form >= 7.5:
        feedback.append("Goede uitvoering, kleine verbeterpunten hierboven.")
    elif avg_form < 6.0:
        feedback.append("Verlaag het gewicht en focus eerst op techniek.")

    return feedback


# ---------------------------------------------------------------------------
# Session result
# ---------------------------------------------------------------------------


@dataclass
class SessionResult:
    """Aggregated outcome of a squat session.

    Attributes:
        reps: Total reps detected.
        avg_form_score: Mean form score across all reps (0–10).
        symmetry_score: Mean symmetry score (0–1, 1 = perfect).
        max_depth_angle: Deepest knee angle observed across the session.
        per_rep_scores: Form score for each individual rep.
        feedback: Human-readable feedback strings.
    """

    reps: int
    avg_form_score: float
    symmetry_score: float
    max_depth_angle: float
    per_rep_scores: list[float] = field(default_factory=list)
    feedback: list[str] = field(default_factory=list)


@dataclass
class AnalyzerDiagnostics:
    """Runtime counters for tracking reliability."""

    frames_processed: int = 0
    low_confidence_frames: int = 0
    skipped_frames: int = 0
    lost_tracking_frames: int = 0
    phase_resets: int = 0


# ---------------------------------------------------------------------------
# SquatAnalyzer
# ---------------------------------------------------------------------------


class SquatAnalyzer:
    """Real-time squat analysis from a stream of MoveNet keypoint frames.

    Feed frames one by one with :meth:`update`, then call
    :meth:`get_session_result` to obtain the aggregated :class:`SessionResult`.

    Args:
        depth_threshold: Knee angle (degrees) that must be reached to count a
            rep as "at the bottom".  Default 90° (parallel).
        confidence_threshold: Minimum MoveNet confidence to use a keypoint.
        valgus_threshold: Normalised x-distance for valgus detection.
    """

    def __init__(
        self,
        depth_threshold: float = DEPTH_THRESHOLD_DEG,
        confidence_threshold: float = 0.2,
        valgus_threshold: float = 0.02,
        min_below_frames: int = 2,
        min_above_frames: int = 2,
        lost_reset_frames: int = 5,
    ) -> None:
        self._depth_threshold = depth_threshold
        self._confidence_threshold = confidence_threshold
        self._valgus_threshold = valgus_threshold
        self._min_below_frames = max(1, min_below_frames)
        self._min_above_frames = max(1, min_above_frames)
        self._lost_reset_frames = max(1, lost_reset_frames)

        # Rep detection state
        self._phase: _RepPhase = _RepPhase.STANDING
        self._frame_min_knee: float = 180.0   # lowest angle seen in current rep
        self._frame_min_asymmetry: float | None = None
        self._valgus_in_rep: tuple[bool, bool] = (False, False)
        self._below_count: int = 0
        self._above_count: int = 0
        self._return_count: int = 0
        self._consecutive_lost_frames: int = 0

        # Session accumulation
        self._per_rep_scores: list[float] = []
        self._per_rep_asymmetries: list[float] = []
        self._session_min_depth: float = 180.0
        self._valgus_rep_count: int = 0

        # Latest frame state (for live display)
        self.current_angles: FrameAngles | None = None
        self.diagnostics = AnalyzerDiagnostics()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def update(self, keypoints: npt.NDArray[np.float32]) -> None:
        """Process a single frame.

        Args:
            keypoints: (17, 3) float32 array from MoveNet — (y, x, confidence).
        """
        self.diagnostics.frames_processed += 1
        has_required_keypoints = _required_squat_keypoints_valid(
            keypoints, self._confidence_threshold
        )
        if not has_required_keypoints:
            self.diagnostics.low_confidence_frames += 1

        angles = compute_frame_angles(keypoints, self._confidence_threshold)
        self.current_angles = angles

        knee_avg = angles.knee_avg
        if knee_avg is None or not has_required_keypoints:
            self.diagnostics.skipped_frames += 1
            self.diagnostics.lost_tracking_frames += 1
            self._consecutive_lost_frames += 1
            if self._consecutive_lost_frames >= self._lost_reset_frames:
                self._reset_phase_only()
                self.diagnostics.phase_resets += 1
            return  # insufficient confidence — skip frame

        self._consecutive_lost_frames = 0

        asymmetry = angles.knee_asymmetry
        vl, vr = detect_valgus(keypoints, self._confidence_threshold, self._valgus_threshold)

        self._tick(knee_avg, asymmetry, vl, vr)

    def get_session_result(self) -> SessionResult:
        """Return the aggregated result for the current session.

        Can be called at any point — does not reset state.
        """
        rep_count = len(self._per_rep_scores)
        avg_form = float(np.mean(self._per_rep_scores)) if self._per_rep_scores else 0.0

        if self._per_rep_asymmetries:
            avg_asym: float | None = float(np.mean(self._per_rep_asymmetries))
            sym_score = max(0.0, 1.0 - avg_asym / 90.0)
        else:
            avg_asym = None
            sym_score = 1.0

        # Estimate valgus frequency from per-rep scores implicitly —
        # actual count tracked via _valgus_rep_count
        valgus_count = getattr(self, "_valgus_rep_count", 0)

        feedback = _generate_feedback(
            avg_form=avg_form,
            avg_depth=self._session_min_depth if rep_count else 0.0,
            avg_asymmetry=avg_asym,
            valgus_count=valgus_count,
            rep_count=rep_count,
        )

        return SessionResult(
            reps=rep_count,
            avg_form_score=round(avg_form, 2),
            symmetry_score=round(sym_score, 3),
            max_depth_angle=round(self._session_min_depth, 1),
            per_rep_scores=[round(s, 2) for s in self._per_rep_scores],
            feedback=feedback,
        )

    def reset(self) -> None:
        """Reset all state for a new session."""
        self._phase = _RepPhase.STANDING
        self._frame_min_knee = 180.0
        self._frame_min_asymmetry = None
        self._valgus_in_rep = (False, False)
        self._below_count = 0
        self._above_count = 0
        self._return_count = 0
        self._consecutive_lost_frames = 0
        self._per_rep_scores = []
        self._per_rep_asymmetries = []
        self._session_min_depth = 180.0
        self._valgus_rep_count = 0
        self.current_angles = None
        self.diagnostics = AnalyzerDiagnostics()

    @property
    def rep_count(self) -> int:
        """Number of completed reps in the current session."""
        return len(self._per_rep_scores)

    @property
    def last_form_score(self) -> float | None:
        """Most recent completed-rep form score."""
        return self._per_rep_scores[-1] if self._per_rep_scores else None

    # ------------------------------------------------------------------
    # Internal state machine
    # ------------------------------------------------------------------

    def _tick(
        self,
        knee_avg: float,
        asymmetry: float | None,
        valgus_left: bool,
        valgus_right: bool,
    ) -> None:
        """Advance the rep-detection state machine by one frame."""
        if self._phase == _RepPhase.STANDING:
            if knee_avg < self._depth_threshold:
                self._below_count += 1
                if self._below_count >= self._min_below_frames:
                    # Person started descending past the threshold
                    self._phase = _RepPhase.DESCENDING
                    self._frame_min_knee = knee_avg
                    self._frame_min_asymmetry = asymmetry
                    self._valgus_in_rep = (valgus_left, valgus_right)
                    self._above_count = 0
                    self._return_count = 0
            else:
                self._below_count = 0

        elif self._phase == _RepPhase.DESCENDING:
            # Track the deepest point
            if knee_avg < self._frame_min_knee:
                self._frame_min_knee = knee_avg
                self._frame_min_asymmetry = asymmetry
            # Accumulate valgus across frames
            self._valgus_in_rep = (
                self._valgus_in_rep[0] or valgus_left,
                self._valgus_in_rep[1] or valgus_right,
            )
            if knee_avg > self._depth_threshold:
                self._above_count += 1
                if self._above_count >= self._min_above_frames:
                    # Started coming back up
                    self._phase = _RepPhase.ASCENDING
                    self._return_count = 0
            else:
                self._above_count = 0

        elif self._phase == _RepPhase.ASCENDING:
            # Continue tracking valgus on the way up
            self._valgus_in_rep = (
                self._valgus_in_rep[0] or valgus_left,
                self._valgus_in_rep[1] or valgus_right,
            )
            if knee_avg >= self._depth_threshold + 15:
                self._return_count += 1
                if self._return_count >= self._min_above_frames:
                    # Back to standing — complete the rep
                    self._complete_rep()
                    self._phase = _RepPhase.STANDING
                    self._below_count = 0
                    self._above_count = 0
                    self._return_count = 0
            else:
                self._return_count = 0

    def _complete_rep(self) -> None:
        """Finalise a detected rep and record its form score."""
        score = _score_rep(
            min_knee_angle=self._frame_min_knee,
            asymmetry=self._frame_min_asymmetry,
            valgus_left=self._valgus_in_rep[0],
            valgus_right=self._valgus_in_rep[1],
        )
        self._per_rep_scores.append(score)

        if self._frame_min_asymmetry is not None:
            self._per_rep_asymmetries.append(self._frame_min_asymmetry)

        if self._frame_min_knee < self._session_min_depth:
            self._session_min_depth = self._frame_min_knee

        if self._valgus_in_rep[0] or self._valgus_in_rep[1]:
            self._valgus_rep_count = getattr(self, "_valgus_rep_count", 0) + 1

        # Reset intra-rep trackers
        self._frame_min_knee = 180.0
        self._frame_min_asymmetry = None
        self._valgus_in_rep = (False, False)

    def _reset_phase_only(self) -> None:
        """Clear an in-progress rep after sustained tracking loss."""
        self._phase = _RepPhase.STANDING
        self._frame_min_knee = 180.0
        self._frame_min_asymmetry = None
        self._valgus_in_rep = (False, False)
        self._below_count = 0
        self._above_count = 0
        self._return_count = 0
        self._consecutive_lost_frames = 0
