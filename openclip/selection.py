from __future__ import annotations

from copy import deepcopy
from typing import Iterable


def selected_clip_indexes(values: Iterable[bool]) -> list[int]:
    return [index for index, selected in enumerate(values) if selected]


def filter_analysis_payload(payload: dict[str, object], indexes: list[int]) -> dict[str, object]:
    filtered = deepcopy(payload)
    clips = list(payload.get("clips", []))
    if indexes:
        filtered["clips"] = [clips[index] for index in indexes if 0 <= index < len(clips)]
    else:
        filtered["clips"] = clips
    return filtered
