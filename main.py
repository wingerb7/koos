"""KOOS — main entry point.

Wires the full pipeline together:

    camera → MoveNet inference → movement analyzer → optional MobilityAge™ → Supabase

Usage (on RPi5 or Mac with webcam):
    python main.py --user-id <uuid> --calendar-age <int> [--gender male|female]
                   [--device 0] [--model models/movenet_lightning.tflite]
                   [--depth-threshold 90] [--no-save] [--headless]

Press  q  to end the session (not available in headless mode).
Press  r  to reset and start a new session without quitting (not available in headless mode).
"""

from __future__ import annotations

import argparse
import sys
import time

import cv2
import numpy as np

from src.app.client import save_session
from src.camera.pipeline import CameraError, FrameCapture
from src.inference.movenet import MoveNet, SKELETON_EDGES
from src.movement.analyzer import SquatAnalyzer
from src.movement.bicep_curl_analyzer import BicepCurlAnalyzer
from src.movement.mobility_age import UserProfile, compute_mobility_age

# ---------------------------------------------------------------------------
# Display detection
# ---------------------------------------------------------------------------


def _has_display() -> bool:
    """Return True if a display is available for cv2.imshow."""
    import os
    if os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"):
        return True
    # On macOS there is no DISPLAY env var but imshow works fine
    import platform
    return platform.system() == "Darwin"


# ---------------------------------------------------------------------------
# Console colours (ANSI)
# ---------------------------------------------------------------------------

_RESET = "\033[0m"
_BOLD = "\033[1m"
_CYAN = "\033[96m"
_GREEN = "\033[92m"
_YELLOW = "\033[93m"
_RED = "\033[91m"


def _c(text: str, colour: str) -> str:
    return f"{colour}{text}{_RESET}"


# ---------------------------------------------------------------------------
# Overlay drawing
# ---------------------------------------------------------------------------

_KP_COLOUR = (0, 255, 200)      # cyan-green keypoints
_EDGE_COLOUR = (0, 200, 255)    # yellow-cyan skeleton
_CURL_EDGE_COLOUR = (80, 220, 80)
_TEXT_BG = (10, 10, 10)
_CONFIDENCE_THRESHOLD = 0.3


def _draw_overlay(
    frame: np.ndarray,
    keypoints: np.ndarray,
    reps: int,
    form_score: float | None,
    fps: float,
) -> np.ndarray:
    """Draw skeleton, rep counter, and form score on the frame in-place.

    Args:
        frame: BGR image from OpenCV.
        keypoints: (17, 3) float32 array from MoveNet.
        reps: Current rep count for this session.
        form_score: Form score of the last completed rep, or None.
        fps: Current frames-per-second for performance monitoring.

    Returns:
        The annotated frame (same array, modified in-place).
    """
    h, w = frame.shape[:2]

    # --- Skeleton edges ---
    for a_idx, b_idx in SKELETON_EDGES:
        a = keypoints[a_idx]
        b = keypoints[b_idx]
        if a[2] < _CONFIDENCE_THRESHOLD or b[2] < _CONFIDENCE_THRESHOLD:
            continue
        pt_a = (int(a[1] * w), int(a[0] * h))
        pt_b = (int(b[1] * w), int(b[0] * h))
        cv2.line(frame, pt_a, pt_b, _EDGE_COLOUR, 2, cv2.LINE_AA)

    # --- Keypoints ---
    for kp in keypoints:
        if kp[2] < _CONFIDENCE_THRESHOLD:
            continue
        cx, cy = int(kp[1] * w), int(kp[0] * h)
        cv2.circle(frame, (cx, cy), 4, _KP_COLOUR, -1, cv2.LINE_AA)

    # --- HUD ---
    lines = [
        f"REPS: {reps}",
        f"FORM: {form_score:.1f}" if form_score is not None else "FORM: --",
        f"FPS:  {fps:.0f}",
    ]
    for i, line in enumerate(lines):
        y = 30 + i * 28
        cv2.rectangle(frame, (8, y - 20), (160, y + 6), _TEXT_BG, -1)
        cv2.putText(
            frame, line, (12, y),
            cv2.FONT_HERSHEY_SIMPLEX, 0.65, (220, 220, 220), 1, cv2.LINE_AA,
        )

    return frame


def _draw_curl_overlay(
    frame: np.ndarray,
    keypoints: np.ndarray,
    analyzer: BicepCurlAnalyzer,
    fps: float,
) -> np.ndarray:
    """Draw bicep-curl HUD and the active arm skeleton on the frame."""
    h, w = frame.shape[:2]
    state = analyzer.current_state

    arm_edges = {
        "left": ((5, 7), (7, 9)),
        "right": ((6, 8), (8, 10)),
    }
    active_arm = state.active_arm or analyzer.active_arm
    sides = (active_arm,) if active_arm in arm_edges else ("left", "right")

    for side in sides:
        for a_idx, b_idx in arm_edges[side]:
            a = keypoints[a_idx]
            b = keypoints[b_idx]
            if a[2] < _CONFIDENCE_THRESHOLD or b[2] < _CONFIDENCE_THRESHOLD:
                continue
            pt_a = (int(a[1] * w), int(a[0] * h))
            pt_b = (int(b[1] * w), int(b[0] * h))
            cv2.line(frame, pt_a, pt_b, _CURL_EDGE_COLOUR, 4, cv2.LINE_AA)

    arm_indices = (5, 7, 9, 6, 8, 10)
    for idx in arm_indices:
        kp = keypoints[idx]
        if kp[2] < _CONFIDENCE_THRESHOLD:
            continue
        cx, cy = int(kp[1] * w), int(kp[0] * h)
        cv2.circle(frame, (cx, cy), 6, _KP_COLOUR, -1, cv2.LINE_AA)

    angle = f"{state.elbow_angle:.0f}°" if state.elbow_angle is not None else "--"
    form_score = analyzer.last_form_score
    if form_score is None:
        form_score = state.form_score if state.form_score > 0 else None

    lines = [
        "EXERCISE: CURL",
        f"REPS: {analyzer.rep_count}",
        f"ELBOW ANGLE: {angle}",
        f"FORM: {form_score:.1f}" if form_score is not None else "FORM: --",
        f"FPS:  {fps:.0f}",
    ]
    for i, line in enumerate(lines):
        y = 30 + i * 28
        cv2.rectangle(frame, (8, y - 20), (230, y + 6), _TEXT_BG, -1)
        cv2.putText(
            frame, line, (12, y),
            cv2.FONT_HERSHEY_SIMPLEX, 0.62, (220, 220, 220), 1, cv2.LINE_AA,
        )

    return frame


# ---------------------------------------------------------------------------
# Session summary printing
# ---------------------------------------------------------------------------


def _print_summary(session_result, mobility_result) -> None:
    """Print a formatted session summary to the console."""
    print()
    print(_c("━" * 52, _CYAN))
    print(_c("  KOOS — SESSION RESULT", _BOLD))
    print(_c("━" * 52, _CYAN))
    print(f"  Reps           : {session_result.reps}")
    print(f"  Avg form score : {session_result.avg_form_score:.2f} / 10")
    print(f"  Symmetry       : {session_result.symmetry_score:.3f}")
    print(f"  Max depth      : {session_result.max_depth_angle:.1f}°")
    print()
    print(_c("  MOBILITY AGE™", _BOLD))
    print(f"  Calendar age   : {mobility_result.calendar_age}")

    ma_colour = _GREEN if mobility_result.delta <= 0 else (
        _YELLOW if mobility_result.delta <= 8 else _RED
    )
    print(f"  Mobility Age™  : {_c(str(mobility_result.mobility_age), ma_colour)}")
    print(f"  Delta          : {mobility_result.delta:+.1f} jaar")
    print(f"  → {mobility_result.interpretation}")
    print()
    cs = mobility_result.component_scores
    print("  Components:")
    print(f"    Depth age    : {cs.get('depth_age', '?'):.1f}")
    print(f"    Form age     : {cs.get('form_age', '?'):.1f}")
    print(f"    Symmetry age : {cs.get('symmetry_age', '?'):.1f}")
    print(f"    Consistency  : {cs.get('consistency_adjustment', 0):+.1f} jr")
    print()
    if session_result.feedback:
        print(_c("  Feedback:", _BOLD))
        for line in session_result.feedback:
            print(f"    • {line}")
    print(_c("━" * 52, _CYAN))
    print()


def _print_curl_summary(session_result, analyzer: BicepCurlAnalyzer) -> None:
    """Print a formatted bicep curl session summary."""
    state = analyzer.current_state
    angle = f"{state.elbow_angle:.1f}°" if state.elbow_angle is not None else "--"
    print()
    print(_c("━" * 52, _CYAN))
    print(_c("  KOOS — BICEP CURL SESSION RESULT", _BOLD))
    print(_c("━" * 52, _CYAN))
    print(f"  Reps           : {session_result.reps}")
    print(f"  Avg form score : {session_result.avg_form_score:.2f} / 10")
    print(f"  Active arm     : {analyzer.active_arm or '--'}")
    print(f"  Elbow angle    : {angle}")
    print(f"  Range of motion: {analyzer.range_of_motion:.1f}°")
    print("  Mobility Age™  : skipped for bicep_curl")
    if session_result.feedback:
        print()
        print(_c("  Feedback:", _BOLD))
        for line in session_result.feedback:
            print(f"    • {line}")
    print(_c("━" * 52, _CYAN))
    print()


# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="KOOS squat analyzer")
    p.add_argument(
        "--exercise",
        choices=["squat", "bicep_curl"],
        default="squat",
        help="Exercise analyzer to run",
    )
    p.add_argument("--user-id", default="local-dev", help="Supabase user UUID")
    p.add_argument("--calendar-age", type=int, default=35, help="User age in years")
    p.add_argument("--gender", choices=["male", "female"], default="male")
    p.add_argument("--device", type=int, default=0, help="Camera device index")
    p.add_argument(
        "--model",
        default="models/movenet_lightning.tflite",
        help="Path to movenet_lightning.tflite",
    )
    p.add_argument(
        "--depth-threshold",
        type=float,
        default=90.0,
        help="Knee angle threshold for rep detection (degrees)",
    )
    p.add_argument(
        "--no-save",
        action="store_true",
        help="Skip saving results to Supabase",
    )
    p.add_argument(
        "--headless",
        action="store_true",
        help="Disable cv2.imshow (for RPi without a display)",
    )
    p.add_argument(
        "--duration",
        type=float,
        default=None,
        help="Stop after this many seconds (useful for headless sessions)",
    )
    p.add_argument(
        "--max-reps",
        type=int,
        default=None,
        help="Stop after this many detected reps",
    )
    return p.parse_args()


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------


def run(args: argparse.Namespace) -> None:
    """Open the camera and run the real-time squat analysis loop.

    The loop runs until the user presses  q  (quit) or  r  (reset session).
    On quit it computes the Mobility Age™, prints a summary, and optionally
    saves to Supabase.
    """
    headless = args.headless or not _has_display()
    if headless:
        print(_c("Headless mode — geen display output.", _YELLOW))

    profile = UserProfile(calendar_age=args.calendar_age, gender=args.gender)

    print(_c(f"\nKOOS — loading model: {args.model}", _CYAN))
    try:
        model = MoveNet(model_path=args.model)
    except Exception as exc:
        print(_c(f"[ERROR] Could not load model: {exc}", _RED))
        print("  → Download movenet_lightning.tflite and place it in models/")
        sys.exit(1)

    if args.exercise == "bicep_curl":
        analyzer = BicepCurlAnalyzer()
    else:
        analyzer = SquatAnalyzer(depth_threshold=args.depth_threshold)

    print(_c(f"Opening camera (device {args.device})…", _CYAN))
    try:
        cam = FrameCapture(device_index=args.device, width=640, height=480, fps=30)
        cam.open()
    except CameraError as exc:
        print(_c(f"[ERROR] Camera: {exc}", _RED))
        sys.exit(1)

    info = cam.info
    print(
        _c(
            f"Camera: {info.backend} {info.width}x{info.height} @ {info.fps:.1f} FPS",
            _CYAN,
        )
    )
    exercise_label = "bicep curl" if args.exercise == "bicep_curl" else "squat"
    print(_c(f"Running {exercise_label} — press  q  to end session,  r  to reset.\n", _GREEN))

    last_form_score: float | None = None
    last_rep_count = 0
    start_time = time.perf_counter()
    t_prev = time.perf_counter()
    fps = 0.0
    preprocess_ms = 0.0
    inference_ms = 0.0
    analysis_ms = 0.0
    timed_frames = 0
    interrupted = False

    try:
        for frame in cam.frames():
            if args.duration is not None and (time.perf_counter() - start_time) >= args.duration:
                print(_c("\n  [STOP] Duration reached.\n", _YELLOW))
                break

            # --- Inference ---
            keypoints = model.predict(frame)
            timings = model.last_timings

            # --- Analysis ---
            t_analysis_start = time.perf_counter()
            analyzer.update(keypoints)
            t_analysis_end = time.perf_counter()

            timed_frames += 1
            preprocess_ms += (timings.preprocess_ms - preprocess_ms) / timed_frames
            inference_ms += (timings.inference_ms - inference_ms) / timed_frames
            frame_analysis_ms = (t_analysis_end - t_analysis_start) * 1000.0
            analysis_ms += (frame_analysis_ms - analysis_ms) / timed_frames

            # Detect a newly completed rep for console feedback
            current_reps = analyzer.rep_count
            if current_reps > last_rep_count:
                last_rep_count = current_reps
                last_form_score = analyzer.last_form_score

                if args.exercise == "bicep_curl":
                    state = analyzer.current_state
                    elbow_str = f"{state.elbow_angle:.0f}°" if state.elbow_angle else "?"
                    print(
                        f"  Rep {current_reps:2d} | "
                        f"form {last_form_score:.1f} | "
                        f"elbow {elbow_str}"
                    )
                else:
                    angles = analyzer.current_angles
                    knee_str = (
                        f"{angles.knee_avg:.0f}°" if angles and angles.knee_avg else "?"
                    )
                    print(
                        f"  Rep {current_reps:2d} | "
                        f"form {last_form_score:.1f} | "
                        f"knee {knee_str}"
                    )

                if args.max_reps is not None and current_reps >= args.max_reps:
                    print(_c("\n  [STOP] Max reps reached.\n", _YELLOW))
                    break

            # --- FPS ---
            t_now = time.perf_counter()
            fps = 0.9 * fps + 0.1 * (1.0 / max(t_now - t_prev, 1e-6))
            t_prev = t_now

            # --- Draw overlay (only when display is available) ---
            if not headless:
                if args.exercise == "bicep_curl":
                    annotated = _draw_curl_overlay(frame.copy(), keypoints, analyzer, fps)
                else:
                    annotated = _draw_overlay(
                        frame.copy(), keypoints, current_reps, last_form_score, fps
                    )
                cv2.imshow("KOOS", annotated)

                # --- Key handling ---
                key = cv2.waitKey(1) & 0xFF
                if key == ord("q"):
                    break
                if key == ord("r"):
                    print(_c("\n  [RESET] Starting new session…\n", _YELLOW))
                    analyzer.reset()
                    last_rep_count = 0
                    last_form_score = None

    except CameraError as exc:
        print(_c(f"[ERROR] Camera read failed: {exc}", _RED))
    except KeyboardInterrupt:
        interrupted = True
        print(_c("\n  [STOP] Interrupted — finalising session.\n", _YELLOW))
    finally:
        cam.release()
        if not headless:
            cv2.destroyAllWindows()

    # --- Session complete ---
    session_result = analyzer.get_session_result()

    if session_result.reps == 0:
        print(_c("No reps detected — session not saved.", _YELLOW))
        _print_diagnostics(analyzer, preprocess_ms, inference_ms, analysis_ms, fps)
        return

    if args.exercise == "bicep_curl":
        _print_curl_summary(session_result, analyzer)
        _print_diagnostics(analyzer, preprocess_ms, inference_ms, analysis_ms, fps)
        if not args.no_save:
            print(_c(
                "Bicep curl sessions are not saved yet; use --no-save for now.",
                _YELLOW,
            ))
        else:
            print(_c("(--no-save: skipping Supabase)", _YELLOW))
        return

    mobility_result = compute_mobility_age(session_result, profile)
    _print_summary(session_result, mobility_result)
    _print_diagnostics(analyzer, preprocess_ms, inference_ms, analysis_ms, fps)

    if not args.no_save:
        print(_c("Saving to Supabase…", _CYAN), end=" ", flush=True)
        try:
            save_session(session_result, mobility_result, args.user_id)
            print(_c("saved.", _GREEN))
        except Exception as exc:
            print(_c(f"failed: {exc}", _RED))
    else:
        print(_c("(--no-save: skipping Supabase)", _YELLOW))

    if interrupted:
        return


def _print_diagnostics(
    analyzer: SquatAnalyzer | BicepCurlAnalyzer,
    preprocess_ms: float,
    inference_ms: float,
    analysis_ms: float,
    fps: float,
) -> None:
    """Print runtime stability counters collected during the session."""
    d = analyzer.diagnostics
    print(_c("Runtime diagnostics", _BOLD))
    print(f"  FPS estimate         : {fps:.1f}")
    print(f"  Preprocess avg       : {preprocess_ms:.1f} ms")
    print(f"  Inference avg        : {inference_ms:.1f} ms")
    print(f"  Analysis avg         : {analysis_ms:.2f} ms")
    print(f"  Frames processed     : {d.frames_processed}")
    print(f"  Low-confidence frames: {d.low_confidence_frames}")
    print(f"  Skipped frames       : {d.skipped_frames}")
    print(f"  Lost tracking frames : {d.lost_tracking_frames}")
    print(f"  Phase resets         : {d.phase_resets}")


if __name__ == "__main__":
    run(_parse_args())
