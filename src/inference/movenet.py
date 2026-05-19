"""MoveNet Lightning wrapper for KOOS.

Handles model loading, preprocessing, and inference.
Outputs 17 keypoints with display-safe (y, x, confidence) plus pixel geometry.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

try:
    import tflite_runtime.interpreter as tflite
except ImportError:
    import tensorflow.lite as tflite  # type: ignore[no-redef]

# MoveNet Lightning input size
INPUT_SIZE = 192


@dataclass(frozen=True)
class InferenceTimings:
    """Timing diagnostics for the last processed frame."""

    preprocess_ms: float = 0.0
    inference_ms: float = 0.0

# Keypoint index mapping (MoveNet ordering)
KEYPOINTS = {
    0: "nose",
    1: "left_eye",
    2: "right_eye",
    3: "left_ear",
    4: "right_ear",
    5: "left_shoulder",
    6: "right_shoulder",
    7: "left_elbow",
    8: "right_elbow",
    9: "left_wrist",
    10: "right_wrist",
    11: "left_hip",
    12: "right_hip",
    13: "left_knee",
    14: "right_knee",
    15: "left_ankle",
    16: "right_ankle",
}

# Skeleton edges for overlay drawing
SKELETON_EDGES = [
    (0, 1), (0, 2),           # nose → eyes
    (1, 3), (2, 4),           # eyes → ears
    (5, 6),                   # shoulders
    (5, 7), (7, 9),           # left arm
    (6, 8), (8, 10),          # right arm
    (5, 11), (6, 12),         # torso sides
    (11, 12),                 # hips
    (11, 13), (13, 15),       # left leg
    (12, 14), (14, 16),       # right leg
]


class MoveNet:
    """MoveNet Lightning single-pose estimator.

    Args:
        model_path: Path to the .tflite model file.
        confidence_threshold: Minimum confidence to consider a keypoint valid.
    """

    def __init__(self, model_path: str, confidence_threshold: float = 0.3) -> None:
        self.confidence_threshold = confidence_threshold
        self.last_timings = InferenceTimings()
        self._interpreter = tflite.Interpreter(model_path=model_path)
        self._interpreter.allocate_tensors()

        input_details = self._interpreter.get_input_details()
        output_details = self._interpreter.get_output_details()

        self._input_index = input_details[0]["index"]
        self._output_index = output_details[0]["index"]

    def predict(self, frame: npt.NDArray[np.uint8]) -> npt.NDArray[np.float32]:
        """Run inference on a single BGR frame (as returned by OpenCV).

        Args:
            frame: BGR image array of any resolution.

        Returns:
            Array of shape (17, 5). Columns 0-2 are (y, x, confidence), with
            y/x normalised [0, 1] for drawing on the original frame. Columns
            3-4 are (y_px, x_px) in original-frame pixels for geometry.
        """
        t0 = time.perf_counter()
        input_tensor, scale, pad_top, pad_left = self._preprocess(frame)
        t1 = time.perf_counter()
        self._interpreter.set_tensor(self._input_index, input_tensor)
        self._interpreter.invoke()
        t2 = time.perf_counter()
        raw = self._interpreter.get_tensor(self._output_index)
        # raw shape: (1, 1, 17, 3)
        keypoints = raw[0, 0].astype(np.float32, copy=True)
        mapped = self._map_keypoints_to_original_frame(
            keypoints, frame.shape[:2], scale, pad_top, pad_left
        )
        self.last_timings = InferenceTimings(
            preprocess_ms=(t1 - t0) * 1000.0,
            inference_ms=(t2 - t1) * 1000.0,
        )
        return mapped

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _preprocess(
        self,
        frame: npt.NDArray[np.uint8],
    ) -> tuple[npt.NDArray[np.uint8], float, int, int]:
        """Resize with letterboxing and convert BGR → RGB for the model.

        MoveNet requires a square 192x192 tensor. A direct resize would stretch
        640x480 frames and corrupt downstream angles, so we preserve aspect
        ratio and pad the remaining area.
        """
        import cv2

        h, w = frame.shape[:2]
        scale = INPUT_SIZE / float(max(h, w))
        resized_w = int(round(w * scale))
        resized_h = int(round(h * scale))
        pad_left = (INPUT_SIZE - resized_w) // 2
        pad_top = (INPUT_SIZE - resized_h) // 2

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        resized = cv2.resize(rgb, (resized_w, resized_h))
        square = np.zeros((INPUT_SIZE, INPUT_SIZE, 3), dtype=np.uint8)
        square[pad_top:pad_top + resized_h, pad_left:pad_left + resized_w] = resized
        return np.expand_dims(square, axis=0), scale, pad_top, pad_left

    def _map_keypoints_to_original_frame(
        self,
        keypoints: npt.NDArray[np.float32],
        frame_shape: tuple[int, int],
        scale: float,
        pad_top: int,
        pad_left: int,
    ) -> npt.NDArray[np.float32]:
        """Map model-square coordinates back to the original camera frame."""
        h, w = frame_shape
        y_in = keypoints[:, 0] * INPUT_SIZE
        x_in = keypoints[:, 1] * INPUT_SIZE

        y_px = (y_in - pad_top) / scale
        x_px = (x_in - pad_left) / scale
        y_px = np.clip(y_px, 0.0, float(max(h - 1, 0)))
        x_px = np.clip(x_px, 0.0, float(max(w - 1, 0)))

        mapped = np.zeros((keypoints.shape[0], 5), dtype=np.float32)
        mapped[:, 0] = y_px / float(max(h, 1))
        mapped[:, 1] = x_px / float(max(w, 1))
        mapped[:, 2] = keypoints[:, 2]
        mapped[:, 3] = y_px
        mapped[:, 4] = x_px
        return mapped
