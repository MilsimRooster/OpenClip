from pathlib import Path
from types import SimpleNamespace

from openclip.video_preview import (
    build_ffmpeg_video_preview_command,
    ensure_clip_video_preview,
    video_preview_cache_path,
)


def test_video_preview_cache_path_is_stable_and_filesystem_safe(tmp_path: Path):
    source = tmp_path / "GH:010164.MP4"
    clip = {"rank": 4, "start": 12.345, "end": 42.678}

    path = video_preview_cache_path(source, clip, tmp_path)

    assert path.name == "GH-010164_clip_04_12345_42678_v2.mp4"


def test_build_ffmpeg_video_preview_command_renders_short_local_clip(tmp_path: Path):
    output = tmp_path / "preview.mp4"
    command = build_ffmpeg_video_preview_command(
        "ffmpeg.exe",
        "source.mp4",
        {"rank": 1, "start": 10.0, "end": 40.0},
        output,
    )

    assert command[:2] == ["ffmpeg.exe", "-y"]
    assert "-ss" in command
    assert "10.000" in command
    assert "-t" in command
    assert "30.000" in command
    assert "-c:v" in command
    assert "libx264" in command
    assert "-vf" in command
    assert "scale=w='min(960,iw)':h=-2" in command
    assert str(output) == command[-1]


def test_ensure_clip_video_preview_uses_existing_cache(tmp_path: Path):
    source = tmp_path / "video.mp4"
    output = video_preview_cache_path(source, {"rank": 1, "start": 0, "end": 10}, tmp_path)
    output.write_bytes(b"cached")
    calls = []

    def fake_runner(command):
        calls.append(command)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    result = ensure_clip_video_preview(source, {"rank": 1, "start": 0, "end": 10}, tmp_path, runner=fake_runner)

    assert result == output
    assert calls == []


def test_ensure_clip_video_preview_renders_missing_cache(tmp_path: Path):
    source = tmp_path / "video.mp4"
    source.write_bytes(b"source")

    def fake_runner(command):
        Path(command[-1]).write_bytes(b"preview")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    result = ensure_clip_video_preview(
        source,
        {"rank": 2, "start": 0, "end": 10},
        tmp_path,
        ffmpeg_exe="ffmpeg.exe",
        runner=fake_runner,
    )

    assert result.exists()
    assert result.read_bytes() == b"preview"
