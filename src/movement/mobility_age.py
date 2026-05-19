"""Mobility Age™ scoring algorithm — core KOOS IP.

Mobility Age™ is a single number that answers: "How old do you move?"
A 35-year-old with a Mobility Age of 48 moves like the average 48-year-old.
A 35-year-old with a Mobility Age of 22 moves like the average 22-year-old.

Pipeline:
    SessionResult (from analyzer.py) + UserProfile
        → component ages  (depth_age, form_age, symmetry_age)
        → weighted average → raw mobility age
        → consistency adjustment
        → MobilityAgeResult

Population norms are labelled # NORM_V1 throughout.
They are derived from published FMS and ROM literature and will be
refined with real KOOS user data in a future iteration.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass, field
from typing import Literal

from src.movement.analyzer import SessionResult

# ---------------------------------------------------------------------------
# Weighting constants — adjust here, nowhere else
# ---------------------------------------------------------------------------

WEIGHT_DEPTH: float = 0.40      # squat depth is the strongest signal
WEIGHT_FORM: float = 0.35       # overall form quality
WEIGHT_SYMMETRY: float = 0.25   # left/right balance

# ---------------------------------------------------------------------------
# Consistency adjustment thresholds
# ---------------------------------------------------------------------------

CONSISTENCY_BONUS_STD: float = 0.5   # stdev below this → -1 year
CONSISTENCY_MALUS_STD: float = 2.0   # stdev above this → +2 years
CONSISTENCY_BONUS_YEARS: float = 1.0
CONSISTENCY_MALUS_YEARS: float = 2.0

# ---------------------------------------------------------------------------
# Age bracket boundaries used for interpolation
# ---------------------------------------------------------------------------

# Youngest possible output age (better than any norm)
_AGE_FLOOR: float = 18.0
# Oldest possible output age (worse than any norm)
_AGE_CEILING: float = 75.0

# ---------------------------------------------------------------------------
# Population norms  # NORM_V1
#
# Each table is a list of (age_midpoint, threshold) tuples, ordered young→old.
# Depth norm: knee angle at deepest point — LOWER is better (deeper squat).
# Form norm:  avg_form_score — HIGHER is better.
# ---------------------------------------------------------------------------

# (age_midpoint, expected_max_knee_angle_degrees)  # NORM_V1
_DEPTH_NORMS: list[tuple[float, float]] = [
    (25.0, 85.0),
    (35.0, 90.0),
    (45.0, 95.0),
    (55.0, 100.0),
    (65.0, 108.0),
    (72.5, 115.0),
]

# (age_midpoint, expected_min_form_score)  # NORM_V1
_FORM_NORMS: list[tuple[float, float]] = [
    (25.0, 8.0),
    (35.0, 7.5),
    (45.0, 7.0),
    (55.0, 6.5),
    (65.0, 6.0),
    (72.5, 5.5),
]

# Symmetry is age-independent; mapped linearly from score → age  # NORM_V1
_SYMMETRY_BEST_SCORE: float = 9.0   # → _AGE_FLOOR
_SYMMETRY_WORST_SCORE: float = 5.0  # → _AGE_CEILING

# ---------------------------------------------------------------------------
# Gender type
# ---------------------------------------------------------------------------

Gender = Literal["male", "female"]

# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class UserProfile:
    """Static attributes of the person being assessed.

    Args:
        calendar_age: Age in whole years.
        gender: Biological sex — reserved for future norm stratification.
    """

    calendar_age: int
    gender: Gender


@dataclass
class MobilityAgeResult:
    """Output of the Mobility Age™ algorithm.

    Attributes:
        mobility_age: The computed age-equivalent (1 decimal place).
        calendar_age: The person's actual age (from :class:`UserProfile`).
        delta: ``mobility_age - calendar_age``.  Negative = moving younger.
        component_scores: Breakdown dict with ``depth_age``, ``form_age``,
            ``symmetry_age``, and ``consistency_adjustment`` keys.
        interpretation: Human-readable Dutch verdict string.
        trend: Placeholder for longitudinal delta (filled from Supabase later).
    """

    mobility_age: float
    calendar_age: int
    delta: float
    component_scores: dict[str, float] = field(default_factory=dict)
    interpretation: str = ""
    trend: float | None = None  # filled from session history later


# ---------------------------------------------------------------------------
# Interpolation helpers
# ---------------------------------------------------------------------------


def _interpolate_age_from_depth(knee_angle: float) -> float:
    """Convert a knee angle at deepest squat point to a movement-age equivalent.

    Lower knee angle (deeper squat) → younger movement age.

    The norm table maps age midpoints to *maximum expected* knee angles.
    A measurement equal to the norm for age bracket X yields age X.
    Better than the youngest norm → floor age.  Worse than oldest → ceiling.

    Args:
        knee_angle: Observed minimum knee angle in degrees.

    Returns:
        Equivalent movement age in years.
    """
    norms = _DEPTH_NORMS  # (age, max_angle): lower angle = younger

    # Better than the best norm → floor
    if knee_angle <= norms[0][1]:
        return _AGE_FLOOR

    # Worse than the worst norm → ceiling
    if knee_angle >= norms[-1][1]:
        return _AGE_CEILING

    # Linear interpolation between adjacent brackets
    for i in range(len(norms) - 1):
        age_lo, threshold_lo = norms[i]
        age_hi, threshold_hi = norms[i + 1]
        if threshold_lo <= knee_angle <= threshold_hi:
            t = (knee_angle - threshold_lo) / (threshold_hi - threshold_lo)
            return age_lo + t * (age_hi - age_lo)

    return _AGE_CEILING  # unreachable, satisfies type checker


def _interpolate_age_from_form(form_score: float) -> float:
    """Convert an avg_form_score to a movement-age equivalent.

    Higher form score → younger movement age.

    The norm table maps age midpoints to *minimum expected* form scores.
    A measurement equal to the norm for age bracket X yields age X.
    Better than the youngest norm → floor.  Worse than oldest → ceiling.

    Args:
        form_score: Average form score in [0, 10].

    Returns:
        Equivalent movement age in years.
    """
    norms = _FORM_NORMS  # (age, min_score): higher score = younger

    # Better than the best norm → floor
    if form_score >= norms[0][1]:
        return _AGE_FLOOR

    # Worse than the worst norm → ceiling
    if form_score <= norms[-1][1]:
        return _AGE_CEILING

    # Linear interpolation between adjacent brackets
    # Note: scores decrease as age increases, so iterate in reverse
    for i in range(len(norms) - 1):
        age_lo, score_lo = norms[i]
        age_hi, score_hi = norms[i + 1]
        # score_lo > score_hi (norms drop with age)
        if score_hi <= form_score <= score_lo:
            t = (score_lo - form_score) / (score_lo - score_hi)
            return age_lo + t * (age_hi - age_lo)

    return _AGE_CEILING  # unreachable


def _interpolate_age_from_symmetry(symmetry_score: float) -> float:
    """Convert a symmetry score to a movement-age equivalent.

    Symmetry norms are age-independent — everyone is held to the same standard.
    The score is linearly mapped from [best, worst] to [floor, ceiling].

    Args:
        symmetry_score: Value in [0, 1] from :class:`~analyzer.SessionResult`,
            scaled to [0, 10] internally.  Values outside [0, 10] are clamped.

    Returns:
        Equivalent movement age in years.
    """
    # SessionResult.symmetry_score is [0, 1]; scale to [0, 10] for consistency
    # with the rest of the scoring surface.
    score_10 = float(symmetry_score) * 10.0
    score_10 = max(0.0, min(10.0, score_10))

    if score_10 >= _SYMMETRY_BEST_SCORE:
        return _AGE_FLOOR

    if score_10 <= _SYMMETRY_WORST_SCORE:
        return _AGE_CEILING

    t = (score_10 - _SYMMETRY_WORST_SCORE) / (
        _SYMMETRY_BEST_SCORE - _SYMMETRY_WORST_SCORE
    )
    # t=0 → worst → ceiling; t=1 → best → floor
    return _AGE_CEILING - t * (_AGE_CEILING - _AGE_FLOOR)


# ---------------------------------------------------------------------------
# Consistency adjustment
# ---------------------------------------------------------------------------


def _consistency_adjustment(per_rep_scores: list[float]) -> float:
    """Return a year adjustment based on rep-to-rep consistency.

    Args:
        per_rep_scores: Form scores for each rep.

    Returns:
        Negative value (bonus) for consistent reps, positive (malus) for
        erratic reps, zero for single-rep sessions or mid-range stdev.
    """
    if len(per_rep_scores) < 2:
        return 0.0

    stdev = statistics.stdev(per_rep_scores)

    if stdev < CONSISTENCY_BONUS_STD:
        return -CONSISTENCY_BONUS_YEARS  # consistent → younger
    if stdev > CONSISTENCY_MALUS_STD:
        return +CONSISTENCY_MALUS_YEARS  # erratic → older
    return 0.0


# ---------------------------------------------------------------------------
# Interpretation
# ---------------------------------------------------------------------------


def _interpret(delta: float) -> str:
    """Generate a Dutch-language interpretation of the Mobility Age™ delta.

    Args:
        delta: ``mobility_age - calendar_age``.  Negative means moving younger.

    Returns:
        A single Dutch sentence describing the result.
    """
    if delta <= -5:
        return (
            f"Je beweegt als iemand {abs(delta):.0f} jaar jonger. Uitstekend."
        )
    if delta <= 0:
        return "Je beweegt op je leeftijd. Goed."
    if delta <= 8:
        return f"Je beweegt {delta:.0f} jaar ouder dan je kalenderleeftijd."
    return (
        "Je beweegt significant ouder dan je leeftijd. "
        "KOOS kan je helpen dit te verbeteren."
    )


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------


def compute_mobility_age(
    session: SessionResult,
    profile: UserProfile,
) -> MobilityAgeResult:
    """Compute the Mobility Age™ score for a completed squat session.

    This is the primary public function of this module.  All other helpers
    are implementation details.

    Algorithm (four steps):

    1. Convert each movement component to an age-equivalent using population
       norms (# NORM_V1 — to be refined with real user data).
    2. Compute a weighted average of the three component ages.
    3. Apply a consistency bonus/malus based on rep-to-rep variance.
    4. Build and return a :class:`MobilityAgeResult` with interpretation.

    Args:
        session: The :class:`~analyzer.SessionResult` from a squat session.
        profile: The :class:`UserProfile` of the person being assessed.

    Returns:
        A :class:`MobilityAgeResult` with all fields populated except
        :attr:`~MobilityAgeResult.trend` (requires session history).
    """
    # ------------------------------------------------------------------
    # Step 1 — Component ages
    # ------------------------------------------------------------------
    depth_age = _interpolate_age_from_depth(session.max_depth_angle)
    form_age = _interpolate_age_from_form(session.avg_form_score)
    symmetry_age = _interpolate_age_from_symmetry(session.symmetry_score)

    # ------------------------------------------------------------------
    # Step 2 — Weighted average
    # ------------------------------------------------------------------
    raw_age = (
        depth_age * WEIGHT_DEPTH
        + form_age * WEIGHT_FORM
        + symmetry_age * WEIGHT_SYMMETRY
    )

    # ------------------------------------------------------------------
    # Step 3 — Consistency adjustment
    # ------------------------------------------------------------------
    adjustment = _consistency_adjustment(session.per_rep_scores)
    adjusted_age = raw_age + adjustment

    # Clamp final result to plausible range
    mobility_age = round(
        max(_AGE_FLOOR, min(_AGE_CEILING, adjusted_age)), 1
    )

    # ------------------------------------------------------------------
    # Step 4 — Output
    # ------------------------------------------------------------------
    delta = round(mobility_age - profile.calendar_age, 1)
    interpretation = _interpret(delta)

    component_scores: dict[str, float] = {
        "depth_age": round(depth_age, 1),
        "form_age": round(form_age, 1),
        "symmetry_age": round(symmetry_age, 1),
        "consistency_adjustment": round(adjustment, 1),
    }

    return MobilityAgeResult(
        mobility_age=mobility_age,
        calendar_age=profile.calendar_age,
        delta=delta,
        component_scores=component_scores,
        interpretation=interpretation,
        trend=None,
    )
