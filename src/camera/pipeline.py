"""Camera capture pipeline for KOOS.

Automatically selects the best available backend:
- On Raspberry Pi (aarch64 / armv7l): uses picamera2 via libcamera for
  lower latency and better exposure control with Camera Module 3 NoIR.
- On all other platforms (Mac, Linux x86): falls back to OpenCV VideoCapture.

Public API is identical for both backends:
    cam = FrameCapture(...)
    cam.open()
    for frame in cam.frames():   # yields BGR uint8 ndarray
        ...
    cam.release()

Context-manager and open_camera() helper work on both backends.
"""

from __future__ import annotations

import platform
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Generator

import cv2
import numpy as np
import numpy.typing as npt

# ---------------------------------------------------------------------------
# Backend selection
# ---------------------------------------------------------------------------

_IS_RPI = platform.machine() in ("aarch64", "armv7l")


class CameraError(Exception):
    """Raised when the camera cannot be opened or a frame cannot be read."""


@dataclass(frozen=True)
class CameraInfo:
    """Runtime camera settings after backend negotiation."""

    backend: str
    width: int
    height: int
    fps: float


# ---------------------------------------------------------------------------
# picamera2 backend (RPi only)
# ---------------------------------------------------------------------------

class _PiCamera2Capture:
    """picamera2-backed frame capture for Raspberry Pi."""

    def __init__(self, width: int, height: int, fps: int) -> None:
        self._width = width
        self._height = height
        self._fps = fps
        self._cam = None
        self.info = CameraInfo("picamera2", width, height, float(fps))

    def open(self) -> None:
        try:
            from picamera2 import Picamera2  # type: ignore[import]
        except ImportError as exc:
            raise CameraError(
                "picamera2 is not installed. Run: sudo apt install python3-picamera2"
            ) from exc

        self._cam = Picamera2()
        config = self._cam.create_video_configuration(
            main={"size": (self._width, self._height), "format": "BGR888"},
            controls={"FrameRate": float(self._fps)},
        )
        self._cam.configure(config)
        self._cam.start()
        self.info = CameraInfo("picamera2", self._width, self._height, float(self._fps))

    def release(self) -> None:
        if self._cam is not None:
            self._cam.stop()
            self._cam.close()
            self._cam = None

    def read(self) -> npt.NDArray[np.uint8]:
        if self._cam is None:
            raise CameraError("Camera is not open. Call open() first.")
        frame = self._cam.capture_array("main")
        # picamera2 returns BGR888 — already BGR, just ensure uint8
        return frame.astype(np.uint8)

    def frames(self) -> Generator[npt.NDArray[np.uint8], None, None]:
        while self._cam is not None:
            yield self.read()


# ---------------------------------------------------------------------------
# OpenCV backend (Mac / Linux x86)
# ---------------------------------------------------------------------------

class _OpenCVCapture:
    """OpenCV VideoCapture-backed frame capture."""

    def __init__(self, device_index: int, width: int, height: int, fps: int) -> None:
        self._device_index = device_index
        self._width = width
        self._height = height
        self._fps = fps
        self._cap: cv2.VideoCapture | None = None
        self.info = CameraInfo("opencv", width, height, float(fps))

    def open(self) -> None:
        self._cap = cv2.VideoCapture(self._device_index)
        if not self._cap.isOpened():
            raise CameraError(f"Cannot open camera at index {self._device_index}")
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, self._width)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self._height)
        self._cap.set(cv2.CAP_PROP_FPS, self._fps)
        actual_w = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH) or self._width)
        actual_h = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or self._height)
        actual_fps = float(self._cap.get(cv2.CAP_PROP_FPS) or self._fps)
        self.info = CameraInfo("opencv", actual_w, actual_h, actual_fps)

    def release(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    def read(self) -> npt.NDArray[np.uint8]:
        if self._cap is None:
            raise CameraError("Camera is not open. Call open() first.")
        ret, frame = self._cap.read()
        if not ret or frame is None:
            raise CameraError("Failed to capture frame.")
        return frame  # type: ignore[return-value]

    def frames(self) -> Generator[npt.NDArray[np.uint8], None, None]:
        while self._cap is not None and self._cap.isOpened():
            yield self.read()


# ---------------------------------------------------------------------------
# Public FrameCapture — delegates to the right backend
# ---------------------------------------------------------------------------

class FrameCapture:
    """Platform-aware camera capture.

    On Raspberry Pi (aarch64/armv7l) uses picamera2; elsewhere uses OpenCV.

    Args:
        device_index: Camera index (OpenCV only; ignored on RPi).
        width: Requested capture width in pixels.
        height: Requested capture height in pixels.
        fps: Requested frames per second.
    """

    def __init__(
        self,
        device_index: int = 0,
        width: int = 640,
        height: int = 480,
        fps: int = 30,
    ) -> None:
        if _IS_RPI:
            self._backend = _PiCamera2Capture(width, height, fps)
        else:
            self._backend = _OpenCVCapture(device_index, width, height, fps)

    def open(self) -> None:
        """Open the camera. Raises CameraError if unavailable."""
        self._backend.open()

    def release(self) -> None:
        """Release the camera resource."""
        self._backend.release()

    def read(self) -> npt.NDArray[np.uint8]:
        """Read and return a single BGR frame (height × width × 3, uint8)."""
        return self._backend.read()

    def frames(self) -> Generator[npt.NDArray[np.uint8], None, None]:
        """Generator that yields BGR frames indefinitely until the camera closes."""
        yield from self._backend.frames()

    @property
    def info(self) -> CameraInfo:
        """Return backend and actual capture settings where available."""
        return self._backend.info

    def __enter__(self) -> "FrameCapture":
        self.open()
        return self

    def __exit__(self, *_: object) -> None:
        self.release()


# ---------------------------------------------------------------------------
# Convenience context manager
# ---------------------------------------------------------------------------

@contextmanager
def open_camera(
    device_index: int = 0,
    width: int = 640,
    height: int = 480,
    fps: int = 30,
) -> Generator[FrameCapture, None, None]:
    """One-liner context manager for camera usage.

    Example::

        with open_camera() as cam:
            for frame in cam.frames():
                ...
    """
    cam = FrameCapture(device_index=device_index, width=width, height=height, fps=fps)
    with cam:
        yield cam
