import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from openclip.clip_export import (
    build_ffmpeg_audio_command,
    export_audio_pack,
    build_clip_pack_folder,
    export_clip_pack,
    export_clip_pack_rows,
    safe_audio_filename,
    safe_clip_filename,
)


def test_build_clip_pack_folder_matches_original_video_name(tmp_path: Path):
    video = tmp_path / "GH010164.MP4"
    video.write_bytes(b"video")

    folder = build_clip_pack_folder(video, tmp_path)

    assert folder == tmp_path / "GH010164_OpenClip_Clips"


def test_build_clip_pack_folder_avoids_overwriting_existing_folder(tmp_path: Path):
    video = tmp_path / "GH010164.MP4"
    (tmp_path / "GH010164_OpenClip_Clips").mkdir()

    folder = build_clip_pack_folder(video, tmp_path)

    assert folder == tmp_path / "GH010164_OpenClip_Clips_2"


def test_safe_clip_filename_keeps_rank_score_and_readable_title():
    clip = {"rank": 3, "score": 82, "title": "Visual Highlight: Move / Push!"}

    assert safe_clip_filename(clip) == "03_score82_visual-highlight-move-push.mp4"


def test_safe_audio_filename_keeps_rank_score_and_readable_title():
    clip = {"rank": 3, "score": 82, "title": "Visual Highlight: Move / Push!"}

    assert safe_audio_filename(clip) == "03_score82_visual-highlight-move-push.wav"


def test_build_ffmpeg_audio_command_extracts_editor_friendly_wav():
    command = build_ffmpeg_audio_command(
        "ffmpeg.exe",
        Path("source.mp4"),
        {"rank": 1, "start": 12.25, "end": 42.25},
        Path("clip.wav"),
    )

    assert command == [
        "ffmpeg.exe",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        "12.250",
        "-i",
        "source.mp4",
        "-t",
        "30.000",
        "-vn",
        "-map",
        "0:a:0",
        "-ac",
        "2",
        "-ar",
        "48000",
        "-c:a",
        "pcm_s16le",
        "clip.wav",
    ]


def test_export_clip_pack_renders_clips_and_writes_metadata(tmp_path: Path):
    video = tmp_path / "GH010164.MP4"
    video.write_bytes(b"video")
    commands = []

    def fake_runner(command):
        commands.append(command)
        Path(command[-1]).write_bytes(b"clip")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    clips = [
        {
            "rank": 1,
            "clip_id": "clip_00-49_to_01-19",
            "score": 82,
            "confidence": 82,
            "title": "Visual Highlight 1",
            "start": 49.5,
            "end": 79.5,
            "duration": 30.0,
            "detection_source": "Motion Spike",
            "content_type": "Highlight",
            "reason": "Selected from motion.",
            "transcript": "No usable speech transcript was detected.",
        },
        {
            "rank": 2,
            "score": 75,
            "title": "Opening Move",
            "start": 0.0,
            "end": 30.0,
            "duration": 30.0,
        },
    ]

    result = export_clip_pack(
        source_video=video,
        clips=clips,
        output_parent=tmp_path,
        ffmpeg_exe=Path("ffmpeg.exe"),
        runner=fake_runner,
    )

    assert result.folder == tmp_path / "GH010164_OpenClip_Clips"
    assert [path.name for path in result.clip_files] == [
        "01_score82_visual-highlight-1.mp4",
        "02_score75_opening-move.mp4",
    ]
    assert len(commands) == 2
    assert commands[0][0] == "ffmpeg.exe"
    assert "-ss" in commands[0]
    assert "-t" in commands[0]
    assert result.json_path.exists()
    assert result.csv_path.exists()
    assert result.summary_path.exists()

    payload = json.loads(result.json_path.read_text(encoding="utf-8"))
    assert payload["source"] == str(video)
    assert payload["clip_count"] == 2
    assert payload["clips"][0]["output_file"] == "01_score82_visual-highlight-1.mp4"
    assert "Visual Highlight 1" in result.summary_path.read_text(encoding="utf-8")


def test_export_audio_pack_renders_wavs_and_writes_metadata(tmp_path: Path):
    video = tmp_path / "GH010164.MP4"
    video.write_bytes(b"video")
    commands = []

    def fake_runner(command):
        commands.append(command)
        Path(command[-1]).write_bytes(b"audio")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    clips = [
        {
            "rank": 1,
            "score": 82,
            "title": "Visual Highlight 1",
            "start": 49.5,
            "end": 79.5,
            "duration": 30.0,
        },
        {
            "rank": 2,
            "score": 75,
            "title": "Opening Move",
            "start": 0.0,
            "end": 30.0,
            "duration": 30.0,
        },
    ]

    result = export_audio_pack(
        source_video=video,
        clips=clips,
        output_parent=tmp_path,
        ffmpeg_exe=Path("ffmpeg.exe"),
        runner=fake_runner,
    )

    assert result.folder == tmp_path / "GH010164_OpenClip_Audio"
    assert [path.name for path in result.audio_files] == [
        "01_score82_visual-highlight-1.wav",
        "02_score75_opening-move.wav",
    ]
    assert len(commands) == 2
    assert "-vn" in commands[0]
    assert result.json_path.exists()
    assert result.csv_path.exists()
    assert result.summary_path.exists()

    payload = json.loads(result.json_path.read_text(encoding="utf-8"))
    assert payload["source"] == str(video)
    assert payload["clip_count"] == 2
    assert payload["clips"][0]["output_file"] == "01_score82_visual-highlight-1.wav"
    assert "Audio-only WAV export" in result.summary_path.read_text(encoding="utf-8")


def test_export_clip_pack_rejects_empty_clip_list(tmp_path: Path):
    video = tmp_path / "GH010164.MP4"

    with pytest.raises(ValueError, match="No clips selected"):
        export_clip_pack(video, [], output_parent=tmp_path, ffmpeg_exe=Path("ffmpeg.exe"))


def test_export_clip_pack_rows_include_editor_friendly_fields():
    rows = export_clip_pack_rows(
        Path("source.mp4"),
        [
            {
                "rank": 1,
                "score": 80,
                "title": "Action",
                "start": 10,
                "end": 40,
                "duration": 30,
                "reason": "Actionable moment.",
            }
        ],
        [Path("01_score80_action.mp4")],
    )

    assert rows == [
        {
            "rank": 1,
            "score": 80,
            "title": "Action",
            "start": 10.0,
            "end": 40.0,
            "duration": 30.0,
            "output_file": "01_score80_action.mp4",
            "source": "source.mp4",
            "reason": "Actionable moment.",
            "transcript": "",
        }
    ]
