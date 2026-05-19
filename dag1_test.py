"""KOOS — Dag 1 test: skeleton overlay op live camerabeeld.

Pipeline:
    Camera → MoveNet Lightning → 17 keypoints → OpenCV overlay

Gebruik:
    python dag1_test.py --model models/movenet_lightning.tflite
    python dag1_test.py --model models/movenet_lightning.tflite --camera 0

Druk 'q' om te stoppen.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

# Zorg dat src/ vindbaar is
sys.path.insert(0, str(Path(__file__).parent))

from src.camera.pipeline import open_camera
from src.inference.movenet import KEYPOINTS, SKELETON_EDGES, MoveNet

# ── Kleuren (BGR) ─────────────────────────────────────────────────────────────
COLOR_KEYPOINT = (0, 255, 0)       # groen
COLOR_EDGE = (255, 255, 0)         # cyaan
COLOR_LOW_CONF = (0, 0, 255)       # rood  (confidence < threshold)
COLOR_TEXT = (255, 255, 255)


def draw_skeleton(
    frame: np.ndarray,
    keypoints: np.ndarray,
    confidence_threshold: float = 0.3,
) -> np.ndarray:
    """Teken keypoints en verbindingen op het frame.

    Args:
        frame: BGR afbeelding (wordt in-place aangepast).
        keypoints: Array (17, 3) met (y, x, confidence), genormaliseerd [0, 1].
        confidence_threshold: Minimum confidence om een keypoint te tonen.

    Returns:
        Frame met overlay.
    """
    h, w = frame.shape[:2]

    # Bereken pixelcoördinaten
    coords: list[tuple[int, int] | None] = []
    for kp in keypoints:
        y_norm, x_norm, conf = kp[:3]
        if conf >= confidence_threshold:
            px = int(x_norm * w)
            py = int(y_norm * h)
            coords.append((px, py))
        else:
            coords.append(None)

    # Teken verbindingen
    for start_idx, end_idx in SKELETON_EDGES:
        p1 = coords[start_idx]
        p2 = coords[end_idx]
        if p1 is not None and p2 is not None:
            cv2.line(frame, p1, p2, COLOR_EDGE, 2, cv2.LINE_AA)

    # Teken keypoints
    for idx, point in enumerate(coords):
        if point is None:
            continue
        conf = keypoints[idx, 2]
        color = COLOR_KEYPOINT if conf >= confidence_threshold else COLOR_LOW_CONF
        cv2.circle(frame, point, 5, color, -1, cv2.LINE_AA)
        cv2.circle(frame, point, 6, (0, 0, 0), 1, cv2.LINE_AA)  # outline

    return frame


def draw_hud(frame: np.ndarray, fps: float, visible_keypoints: int) -> np.ndarray:
    """Teken HUD met FPS en keypoint count."""
    cv2.putText(frame, f"FPS: {fps:.1f}", (10, 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, COLOR_TEXT, 2)
    cv2.putText(frame, f"Keypoints: {visible_keypoints}/17", (10, 60),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, COLOR_TEXT, 2)
    cv2.putText(frame, "KOOS — Dag 1", (10, frame.shape[0] - 15),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (150, 150, 150), 1)
    return frame


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="KOOS dag 1 skeleton overlay")
    parser.add_argument(
        "--model",
        default="models/movenet_lightning.tflite",
        help="Pad naar het MoveNet Lightning .tflite model",
    )
    parser.add_argument(
        "--camera",
        type=int,
        default=0,
        help="Camera device index (default: 0)",
    )
    parser.add_argument(
        "--width", type=int, default=640, help="Capture breedte (default: 640)"
    )
    parser.add_argument(
        "--height", type=int, default=480, help="Capture hoogte (default: 480)"
    )
    parser.add_argument(
        "--confidence",
        type=float,
        default=0.3,
        help="Minimum keypoint confidence (default: 0.3)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    model_path = Path(args.model)
    if not model_path.exists():
        print(f"[ERROR] Model niet gevonden: {model_path}")
        print("  Download het model eerst via: bash scripts/setup_rpi.sh")
        sys.exit(1)

    print(f"[KOOS] Model laden: {model_path}")
    model = MoveNet(str(model_path), confidence_threshold=args.confidence)
    print("[KOOS] Model geladen. Camera openen...")

    # FPS bijhouden
    import time
    fps = 0.0
    frame_count = 0
    t_start = time.perf_counter()

    with open_camera(device_index=args.camera, width=args.width, height=args.height) as cam:
        print("[KOOS] Gestart. Druk 'q' om te stoppen.")
        for frame in cam.frames():
            # Inferentie
            keypoints = model.predict(frame)

            # Overlay
            draw_skeleton(frame, keypoints, args.confidence)

            # Zichtbare keypoints tellen
            visible = int(np.sum(keypoints[:, 2] >= args.confidence))

            # FPS berekenen (rolling, elke seconde)
            frame_count += 1
            elapsed = time.perf_counter() - t_start
            if elapsed >= 1.0:
                fps = frame_count / elapsed
                frame_count = 0
                t_start = time.perf_counter()

            draw_hud(frame, fps, visible)
            cv2.imshow("KOOS — Skeleton Overlay", frame)

            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

    cv2.destroyAllWindows()
    print("[KOOS] Klaar.")


if __name__ == "__main__":
    main()
