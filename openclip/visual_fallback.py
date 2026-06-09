from __future__ import annotations

from pathlib import Path

from openclip.models import ScoredClip


def build_visual_fallback_clips(
    video_path: str | Path,
    top: int = 10,
    max_seconds: float = 30,
    sample_interval_seconds: float = 2.0,
) -> list[ScoredClip]:
    try:
        import cv2
    except ImportError:
        return []

    video_path = Path(video_path)
    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        return []

    try:
        fps = float(capture.get(cv2.CAP_PROP_FPS) or 0)
        frame_count = float(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        duration_seconds = frame_count / fps if fps > 0 and frame_count > 0 else 0.0
        samples = _sample_motion_scores(capture, duration_seconds, sample_interval_seconds, cv2)
    finally:
        capture.release()

    return build_visual_fallback_clips_from_samples(
        samples=samples,
        duration_seconds=duration_seconds,
        clip_seconds=max_seconds,
        top=top,
    )


def build_visual_fallback_clips_from_samples(
    samples: list[tuple[float, float]],
    duration_seconds: float,
    clip_seconds: float,
    top: int,
) -> list[ScoredClip]:
    if duration_seconds <= 0 or top <= 0:
        return []

    clip_seconds = max(5.0, min(float(clip_seconds), float(duration_seconds)))
    if not samples:
        return _timeline_fallback_clips(duration_seconds, clip_seconds, top)

    ranked_samples = sorted(samples, key=lambda item: item[1], reverse=True)
    max_score = max(score for _second, score in ranked_samples) or 1.0
    selected: list[ScoredClip] = []
    windows: list[tuple[float, float]] = []

    for second, score in ranked_samples:
        if len(selected) >= top:
            break
        start, end = _clip_window(second, duration_seconds, clip_seconds)
        if _overlaps_existing(start, end, windows):
            continue
        windows.append((start, end))
        confidence = max(45, min(82, int(45 + (score / max_score) * 37)))
        rank = len(selected) + 1
        selected.append(
            ScoredClip(
                rank=rank,
                clip_id=_clip_id(start, end),
                title=f"Visual Highlight {rank}",
                start=start,
                end=end,
                duration=round(end - start, 3),
                score=confidence,
                confidence=confidence,
                detection_source="Motion Spike",
                content_type="Highlight",
                clip_type="visual_fallback",
                reason="No speech transcript detected; selected from visual motion and frame-change analysis.",
                transcript="No usable speech transcript was detected; this candidate was selected from visual motion.",
            )
        )

    return selected if selected else _timeline_fallback_clips(duration_seconds, clip_seconds, top)


def _sample_motion_scores(capture, duration_seconds: float, interval_seconds: float, cv2) -> list[tuple[float, float]]:
    if duration_seconds <= 0:
        return []
    samples: list[tuple[float, float]] = []
    previous = None
    second = 0.0
    interval_seconds = max(0.5, interval_seconds)

    while second <= duration_seconds:
        capture.set(cv2.CAP_PROP_POS_MSEC, second * 1000)
        ok, frame = capture.read()
        if not ok or frame is None:
            second += interval_seconds
            continue
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray = cv2.resize(gray, (96, 54))
        if previous is not None:
            diff = cv2.absdiff(gray, previous)
            samples.append((second, float(diff.mean())))
        previous = gray
        second += interval_seconds

    return samples


def _timeline_fallback_clips(duration_seconds: float, clip_seconds: float, top: int) -> list[ScoredClip]:
    count = min(top, max(1, int(duration_seconds // max(clip_seconds, 1))))
    clips: list[ScoredClip] = []
    for index in range(count):
        center = duration_seconds * ((index + 1) / (count + 1))
        start, end = _clip_window(center, duration_seconds, clip_seconds)
        rank = index + 1
        clips.append(
            ScoredClip(
                rank=rank,
                clip_id=_clip_id(start, end),
                title=f"Review Window {rank}",
                start=start,
                end=end,
                duration=round(end - start, 3),
                score=40,
                confidence=40,
                detection_source="Visual Distinction",
                content_type="Highlight",
                clip_type="visual_fallback",
                reason="No speech transcript detected; fallback review window from the video timeline.",
                transcript="No usable speech transcript was detected; this is a fallback review window.",
            )
        )
    return clips


def _clip_window(center_seconds: float, duration_seconds: float, clip_seconds: float) -> tuple[float, float]:
    start = max(0.0, center_seconds - clip_seconds * 0.35)
    start = min(start, max(0.0, duration_seconds - clip_seconds))
    end = min(duration_seconds, start + clip_seconds)
    return round(start, 3), round(end, 3)


def _overlaps_existing(start: float, end: float, windows: list[tuple[float, float]]) -> bool:
    for existing_start, existing_end in windows:
        overlap = max(0.0, min(end, existing_end) - max(start, existing_start))
        if overlap >= (end - start) * 0.4:
            return True
    return False


def _clip_id(start: float, end: float) -> str:
    return f"clip_{_time_label(start)}_to_{_time_label(end)}"


def _time_label(seconds: float) -> str:
    rounded = max(0, int(seconds))
    minutes = rounded // 60
    remaining_seconds = rounded % 60
    return f"{minutes:02d}-{remaining_seconds:02d}"
