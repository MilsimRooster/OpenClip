from __future__ import annotations

from pathlib import Path
from typing import Any

import cv2
from PIL import Image, ImageOps, ImageTk


def preview_size_for_width(width: int, min_width: int = 320) -> tuple[int, int]:
    safe_width = max(min_width, int(width))
    return safe_width, round(safe_width * 9 / 16)


def clip_duration(clip: dict[str, Any]) -> float:
    return max(0.0, float(clip.get("end", 0)) - float(clip.get("start", 0)))


def slider_to_seconds(clip: dict[str, Any], slider_value: float) -> float:
    start = float(clip.get("start", 0))
    return min(float(clip.get("end", start)), start + max(0.0, float(slider_value)))


class VideoFrameReader:
    def __init__(self, video_path: str | Path) -> None:
        self.video_path = Path(video_path)
        self.capture = cv2.VideoCapture(str(self.video_path))
        if not self.capture.isOpened():
            raise RuntimeError(f"Unable to open video preview: {self.video_path}")
        fps = self.capture.get(cv2.CAP_PROP_FPS)
        self.fps = fps if fps and fps > 0 else 30.0
        frame_count = self.capture.get(cv2.CAP_PROP_FRAME_COUNT)
        self.duration_seconds = frame_count / self.fps if frame_count and frame_count > 0 else 0.0

    def read_frame(self, seconds: float, size: tuple[int, int]) -> ImageTk.PhotoImage | None:
        frame_index = max(0, round(seconds * self.fps))
        self.capture.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
        return self._read_current_frame(size)

    def read_frame_near(self, seconds: float, size: tuple[int, int]) -> ImageTk.PhotoImage | None:
        target_frame = max(0, round(seconds * self.fps))
        current_frame = int(self.capture.get(cv2.CAP_PROP_POS_FRAMES))
        if current_frame > target_frame or target_frame - current_frame > round(self.fps * 2):
            self.capture.set(cv2.CAP_PROP_POS_FRAMES, target_frame)
        else:
            while int(self.capture.get(cv2.CAP_PROP_POS_FRAMES)) < target_frame:
                if not self.capture.grab():
                    return None
        return self._read_current_frame(size)

    def _read_current_frame(self, size: tuple[int, int]) -> ImageTk.PhotoImage | None:
        ok, frame = self.capture.read()
        if not ok or frame is None:
            return None
        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        image = Image.fromarray(frame)
        fitted = ImageOps.fit(image, size, Image.Resampling.LANCZOS)
        return ImageTk.PhotoImage(fitted)

    def close(self) -> None:
        self.capture.release()
