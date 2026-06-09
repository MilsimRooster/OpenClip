import json
from pathlib import Path

from openclip.analyzer import analyze_video_file
from openclip.models import TranscriptSegment


def test_analyze_video_file_uses_transcriber_and_writes_transcript(tmp_path: Path):
    video = tmp_path / "long.mp4"
    analysis = tmp_path / "long.analysis.json"
    transcript = tmp_path / "long.transcript.json"
    video.write_bytes(b"fake mp4 bytes")

    def fake_transcriber(path: Path, model_name: str) -> list[TranscriptSegment]:
        assert path == video
        assert model_name == "tiny"
        return [
            TranscriptSegment(start=0, end=14, text="Stop guessing at what works."),
            TranscriptSegment(start=14, end=38, text="First test one useful change, then keep the result."),
        ]

    result = analyze_video_file(
        video,
        analysis,
        transcript_output_path=transcript,
        transcriber=fake_transcriber,
        model_name="tiny",
    )

    assert analysis.exists()
    assert transcript.exists()
    transcript_payload = json.loads(transcript.read_text(encoding="utf-8"))
    assert transcript_payload["source"] == str(video)
    assert result.clips[0].score >= 70


def test_analyze_video_file_uses_visual_fallback_when_transcript_is_empty(tmp_path: Path):
    video = tmp_path / "silent-action.mp4"
    analysis = tmp_path / "silent-action.analysis.json"
    transcript = tmp_path / "silent-action.transcript.json"
    video.write_bytes(b"fake mp4 bytes")

    def fake_transcriber(path: Path, model_name: str) -> list[TranscriptSegment]:
        return []

    result = analyze_video_file(
        video,
        analysis,
        transcript_output_path=transcript,
        transcriber=fake_transcriber,
        fallback_builder=lambda *_args, **_kwargs: build_fake_fallback_clip(),
        model_name="tiny",
    )

    saved = json.loads(analysis.read_text(encoding="utf-8"))
    transcript_payload = json.loads(transcript.read_text(encoding="utf-8"))

    assert transcript_payload["segments"] == []
    assert len(result.clips) == 1
    assert saved["clips"][0]["detection_source"] == "Visual Distinction"
    assert saved["settings"]["fallback"] == "visual"


def build_fake_fallback_clip():
    from openclip.models import ScoredClip

    return [
        ScoredClip(
            rank=1,
            clip_id="clip_00-00_to_00-30",
            title="Visual Fallback 1",
            start=0.0,
            end=30.0,
            duration=30.0,
            score=55,
            confidence=55,
            detection_source="Visual Distinction",
            content_type="Highlight",
            clip_type="visual_fallback",
            reason="No speech transcript detected; fallback review window.",
            transcript="No usable speech transcript was detected.",
        )
    ]
