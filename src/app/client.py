"""Supabase client for KOOS.

Handles all communication between the RPi5 and the Supabase backend:
- Persisting squat session results
- Retrieving Mobility Age™ history for trend display in the app

Credentials are loaded exclusively from .env via python-dotenv.
Never hardcode credentials here.

Supabase table schema expected:

    sessions
    --------
    id              uuid  (auto, PK)
    created_at      timestamptz (auto)
    user_id         text
    reps            int
    avg_form_score  float
    symmetry_score  float
    max_depth_angle float
    per_rep_scores  jsonb   (list[float])
    mobility_age    float
    calendar_age    int
    delta           float
    depth_age       float
    form_age        float
    symmetry_age    float
    feedback        jsonb   (list[str])
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv
from supabase import Client, create_client

from src.movement.analyzer import SessionResult
from src.movement.mobility_age import MobilityAgeResult

# Load .env from project root (two levels up from this file)
_ENV_PATH = os.path.join(os.path.dirname(__file__), "..", "..", ".env")
load_dotenv(_ENV_PATH)

_TABLE = "sessions"


def _get_client() -> Client:
    """Create and return a Supabase client using environment credentials.

    Raises:
        EnvironmentError: If ``SUPABASE_URL`` or ``SUPABASE_ANON_KEY``
            are not set in the environment.
    """
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_ANON_KEY")

    if not url or not key:
        raise EnvironmentError(
            "SUPABASE_URL and SUPABASE_ANON_KEY must be set in .env"
        )

    return create_client(url, key)


def save_session(
    session: SessionResult,
    mobility: MobilityAgeResult,
    user_id: str,
) -> dict:
    """Persist a completed squat session to Supabase.

    Args:
        session: The :class:`~analyzer.SessionResult` from the squat analyzer.
        mobility: The :class:`~mobility_age.MobilityAgeResult` computed from
            the session.
        user_id: Identifier for the user (e.g. UUID from Supabase Auth).

    Returns:
        The inserted row as returned by Supabase.

    Raises:
        EnvironmentError: If credentials are missing.
        Exception: On Supabase API errors.
    """
    client = _get_client()

    row = {
        "user_id": user_id,
        "reps": session.reps,
        "avg_form_score": session.avg_form_score,
        "symmetry_score": session.symmetry_score,
        "max_depth_angle": session.max_depth_angle,
        "per_rep_scores": session.per_rep_scores,
        "mobility_age": mobility.mobility_age,
        "calendar_age": mobility.calendar_age,
        "delta": mobility.delta,
        "depth_age": mobility.component_scores.get("depth_age"),
        "form_age": mobility.component_scores.get("form_age"),
        "symmetry_age": mobility.component_scores.get("symmetry_age"),
        "feedback": session.feedback,
    }

    response = client.table(_TABLE).insert(row).execute()
    return response.data[0] if response.data else {}


def get_mobility_age_history(
    user_id: str,
    days: int = 90,
) -> list[dict]:
    """Fetch Mobility Age™ history for a user over the past *days* days.

    Returns rows ordered oldest-first, suitable for feeding directly into
    the React Native trend chart.

    Args:
        user_id: The user whose history to fetch.
        days: How many days back to look. Default 90.

    Returns:
        List of dicts with at least ``created_at`` and ``mobility_age`` keys,
        ordered ascending by date.

    Raises:
        EnvironmentError: If credentials are missing.
        Exception: On Supabase API errors.
    """
    client = _get_client()

    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()

    response = (
        client.table(_TABLE)
        .select("created_at, mobility_age, delta, reps, avg_form_score")
        .eq("user_id", user_id)
        .gte("created_at", since)
        .order("created_at", desc=False)
        .execute()
    )

    return response.data or []
