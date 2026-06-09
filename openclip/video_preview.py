from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path
from typing import Any, Callable

from openclip.clip_export import find_ffmpeg_exe


PREVIEW_CACHE_VERSION = "v2"


def video_preview_cache_path(source_path: str | Path, clip: dict[str, Any], cache_dir: str | Path) -> Path:
    source_path = Path(source_path)
    cache_dir = Path(cache_dir)
    rank = int(clip.get("rank", 0))
    start_ms = round(float(clip.get("start", 0)) * 1000)
    end_ms = round(float(clip.get("end", 0)) * 1000)
    source_stem = re.sub(r"[<>:\"/\\|?*]+", "-", source_path.stem).strip(" .") or "video"
    return cache_dir / f"{source_stem}_clip_{rank:02d}_{start_ms}_{end_ms}_{PREVIEW_CACHE_VERSION}.mp4"


def ensure_clip_video_preview(
    source_path: str | Path,
    clip: dict[str, Any],
    cache_dir: str | Path,
    ffmpeg_exe: str | Path | None = None,
    runner: Callable[[list[str]], subprocess.CompletedProcess] | None = None,
) -> Path:
    source_path = Path(source_path)
    output_path = video_preview_cache_path(source_path, clip, cache_dir)
    if output_path.exists() and output_path.stat().st_size > 0:
        return output_path

    output_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = output_path.with_suffix(".tmp.mp4")
    temp_path.unlink(missing_ok=True)
    ffmpeg = str(ffmpeg_exe or find_ffmpeg_exe())
    command = build_ffmpeg_video_preview_command(ffmpeg, source_path, clip, temp_path)
    completed = (runner or _run_ffmpeg_command)(command)
    if completed.returncode != 0:
        temp_path.unlink(missing_ok=True)
        message = getattr(completed, "stderr", "") or getattr(completed, "stdout", "")
        raise RuntimeError(f"FFmpeg failed while rendering preview: {message}".strip())
    if not temp_path.exists() or temp_path.stat().st_size <= 0:
        raise RuntimeError("FFmpeg did not create a usable preview video.")
    temp_path.replace(output_path)
    return output_path


def build_ffmpeg_video_preview_command(
    ffmpeg_exe: str | Path,
    source_path: str | Path,
    clip: dict[str, Any],
    output_path: str | Path,
) -> list[str]:
    start = float(clip.get("start", 0))
    end = float(clip.get("end", start))
    duration = max(0.0, end - start)
    if duration <= 0:
        raise ValueError(f"Clip #{clip.get('rank', '?')} has an invalid preview range.")
    return [
        str(ffmpeg_exe),
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        _format_seconds(start),
        "-i",
        str(source_path),
        "-t",
        _format_seconds(duration),
        "-map",
        "0:v:0",
        "-map",
        "0:a?",
        "-c:v",
        "libx264",
        "-vf",
        "scale=w='min(960,iw)':h=-2",
        "-preset",
        "ultrafast",
        "-crf",
        "23",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        "-avoid_negative_ts",
        "make_zero",
        "-movflags",
        "+faststart",
        str(output_path),
    ]


def _run_ffmpeg_command(command: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(command, capture_output=True, text=True, check=False, creationflags=_creation_flags())


def _format_seconds(seconds: float) -> str:
    return f"{max(0.0, float(seconds)):.3f}"


def _creation_flags() -> int:
    if os.name == "nt":
        return getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return 0
