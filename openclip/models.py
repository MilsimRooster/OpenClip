from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class TranscriptSegment:
    start: float
    end: float
    text: str

    @property
    def duration(self) -> float:
        return max(0.0, self.end - self.start)


@dataclass(frozen=True)
class ClipCandidate:
    start: float
    end: float
    text: str
    segments: tuple[TranscriptSegment, ...]

    @property
    def duration(self) -> float:
        return max(0.0, self.end - self.start)


@dataclass(frozen=True)
class ScoredClip:
    rank: int
    clip_id: str
    title: str
    start: float
    end: float
    duration: float
    score: int
    confidence: int
    detection_source: str
    content_type: str
    clip_type: str
    reason: str
    transcript: str

    def to_dict(self) -> dict[str, object]:
        return {
            "rank": self.rank,
            "clip_id": self.clip_id,
            "title": self.title,
            "start": round(self.start, 3),
            "end": round(self.end, 3),
            "duration": round(self.duration, 3),
            "score": self.score,
            "confidence": self.confidence,
            "detection_source": self.detection_source,
            "content_type": self.content_type,
            "type": self.clip_type,
            "reason": self.reason,
            "selection_reason": self.reason,
            "transcript": self.transcript,
        }


@dataclass(frozen=True)
class AnalysisResult:
    source: str
    output_path: Path | None
    clips: tuple[ScoredClip, ...]
    settings: dict[str, object]

    def to_dict(self) -> dict[str, object]:
        return {
            "source": self.source,
            "settings": self.settings,
            "clips": [clip.to_dict() for clip in self.clips],
        }
