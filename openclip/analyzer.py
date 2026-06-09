from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from openclip.models import AnalysisResult, TranscriptSegment
from openclip.scoring import build_candidates, rank_candidates
from openclip.transcription import transcribe_with_faster_whisper
from openclip.visual_fallback import build_visual_fallback_clips


def analyze_transcript_file(
    transcript_path: str | Path,
    output_path: str | Path,
    top: int = 10,
    min_seconds: float = 20,
    max_seconds: float = 90,
) -> AnalysisResult:
    transcript_path = Path(transcript_path)
    output_path = Path(output_path)
    payload = json.loads(transcript_path.read_text(encoding="utf-8"))
    segments = [
        TranscriptSegment(
            start=float(item["start"]),
            end=float(item["end"]),
            text=str(item["text"]),
        )
        for item in payload.get("segments", [])
    ]
    candidates = build_candidates(segments, min_seconds=min_seconds, max_seconds=max_seconds)
    clips = tuple(rank_candidates(candidates, top=top))
    result = AnalysisResult(
        source=str(payload.get("source", "")),
        output_path=output_path,
        clips=clips,
        settings={
            "top": top,
            "min_seconds": min_seconds,
            "max_seconds": max_seconds,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "engine": "openclip-heuristic-v1",
        },
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result.to_dict(), indent=2), encoding="utf-8")
    return result


def analyze_video_file(
    video_path: str | Path,
    output_path: str | Path,
    transcript_output_path: str | Path | None = None,
    top: int = 10,
    min_seconds: float = 20,
    max_seconds: float = 90,
    model_name: str = "base",
    device: str = "cpu",
    compute_type: str = "int8",
    transcriber: Callable[[Path, str], list[TranscriptSegment]] = transcribe_with_faster_whisper,
    fallback_builder: Callable[..., list] = build_visual_fallback_clips,
) -> AnalysisResult:
    video_path = Path(video_path)
    output_path = Path(output_path)
    if transcript_output_path is None:
        transcript_output_path = output_path.with_suffix(".transcript.json")
    transcript_output_path = Path(transcript_output_path)

    if transcriber is transcribe_with_faster_whisper:
        segments = transcribe_with_faster_whisper(
            video_path,
            model_name=model_name,
            device=device,
            compute_type=compute_type,
        )
    else:
        segments = transcriber(video_path, model_name)
    transcript_payload = {
        "source": str(video_path),
        "segments": [
            {"start": segment.start, "end": segment.end, "text": segment.text}
            for segment in segments
        ],
    }
    transcript_output_path.parent.mkdir(parents=True, exist_ok=True)
    transcript_output_path.write_text(json.dumps(transcript_payload, indent=2), encoding="utf-8")
    result = analyze_transcript_file(
        transcript_output_path,
        output_path,
        top=top,
        min_seconds=min_seconds,
        max_seconds=max_seconds,
    )
    if result.clips:
        return result

    fallback_clips = tuple(
        fallback_builder(
            video_path,
            top=top,
            max_seconds=max_seconds,
        )
    )
    if not fallback_clips:
        return result

    fallback_result = AnalysisResult(
        source=str(video_path),
        output_path=output_path,
        clips=fallback_clips,
        settings={
            "top": top,
            "min_seconds": min_seconds,
            "max_seconds": max_seconds,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "engine": "openclip-heuristic-v1",
            "fallback": "visual",
        },
    )
    output_path.write_text(json.dumps(fallback_result.to_dict(), indent=2), encoding="utf-8")
    return fallback_result
