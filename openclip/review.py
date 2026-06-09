from __future__ import annotations

from copy import deepcopy
from typing import Iterable

REVIEW_SORT_MODES = ("Confidence", "Duration", "Timeline Position", "Favorites")
REVIEW_STATE_KEYS = {"export_selected", "rejected"}


def prepare_review_clips(clips: Iterable[dict[str, object]]) -> list[dict[str, object]]:
    prepared: list[dict[str, object]] = []
    for clip in clips:
        next_clip = deepcopy(clip)
        next_clip.setdefault("export_selected", True)
        next_clip.setdefault("favorite", False)
        next_clip.setdefault("rejected", False)
        prepared.append(next_clip)
    return prepared


def apply_review_title(clip: dict[str, object], title: str) -> dict[str, object]:
    next_clip = deepcopy(clip)
    cleaned = title.strip()
    if cleaned:
        next_clip["title"] = cleaned
    return next_clip


def apply_review_bounds(
    clip: dict[str, object],
    start: float,
    end: float,
    source_duration: float | None = None,
) -> dict[str, object]:
    if start < 0:
        raise ValueError("Start time cannot be negative.")
    if end <= start:
        raise ValueError("End time must be after start time.")
    if source_duration is not None and end > source_duration:
        raise ValueError(f"End time cannot exceed the source video length ({source_duration:.2f}s).")
    next_clip = deepcopy(clip)
    next_clip["start"] = round(float(start), 3)
    next_clip["end"] = round(float(end), 3)
    next_clip["duration"] = round(float(end) - float(start), 3)
    next_clip["clip_id"] = _clip_id(float(start), float(end))
    return next_clip


def toggle_review_favorite(clip: dict[str, object]) -> dict[str, object]:
    next_clip = deepcopy(clip)
    next_clip["favorite"] = not bool(next_clip.get("favorite", False))
    return next_clip


def reject_review_clip(clip: dict[str, object], rejected: bool = True) -> dict[str, object]:
    next_clip = deepcopy(clip)
    next_clip["rejected"] = bool(rejected)
    if rejected:
        next_clip["export_selected"] = False
    return next_clip


def sort_review_clips(clips: Iterable[dict[str, object]], mode: str) -> list[dict[str, object]]:
    sorted_clips = list(clips)
    if mode == "Duration":
        return sorted(sorted_clips, key=lambda clip: (-float(clip.get("duration", 0)), float(clip.get("start", 0))))
    if mode == "Timeline Position":
        return sorted(sorted_clips, key=lambda clip: float(clip.get("start", 0)))
    if mode == "Favorites":
        return sorted(
            sorted_clips,
            key=lambda clip: (
                not bool(clip.get("favorite", False)),
                bool(clip.get("rejected", False)),
                -int(clip.get("confidence", clip.get("score", 0))),
                float(clip.get("start", 0)),
            ),
        )
    return sorted(
        sorted_clips,
        key=lambda clip: (
            bool(clip.get("rejected", False)),
            -int(clip.get("confidence", clip.get("score", 0))),
            float(clip.get("start", 0)),
        ),
    )


def exportable_review_clips(clips: Iterable[dict[str, object]]) -> list[dict[str, object]]:
    return [
        _strip_review_state(clip)
        for clip in clips
        if bool(clip.get("export_selected", True)) and not bool(clip.get("rejected", False))
    ]


def build_review_payload(payload: dict[str, object], clips: Iterable[dict[str, object]]) -> dict[str, object]:
    reviewed = deepcopy(payload)
    reviewed["clips"] = exportable_review_clips(clips)
    return reviewed


def _strip_review_state(clip: dict[str, object]) -> dict[str, object]:
    cleaned = deepcopy(clip)
    for key in REVIEW_STATE_KEYS:
        cleaned.pop(key, None)
    return cleaned


def _clip_id(start: float, end: float) -> str:
    return f"clip_{_time_label(start)}_to_{_time_label(end)}"


def _time_label(seconds: float) -> str:
    rounded = max(0, int(seconds))
    minutes = rounded // 60
    remaining_seconds = rounded % 60
    return f"{minutes:02d}-{remaining_seconds:02d}"
