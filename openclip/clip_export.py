from __future__ import annotations

import csv
import json
import os
import re
import shutil
import subprocess
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterable


@dataclass(frozen=True)
class ClipPackResult:
    folder: Path
    clip_files: list[Path]
    json_path: Path
    csv_path: Path
    summary_path: Path


@dataclass(frozen=True)
class AudioPackResult:
    folder: Path
    audio_files: list[Path]
    json_path: Path
    csv_path: Path
    summary_path: Path


def build_clip_pack_folder(source_video: str | Path, output_parent: str | Path) -> Path:
    source_video = Path(source_video)
    output_parent = Path(output_parent)
    base_name = f"{_safe_folder_stem(source_video.stem)}_OpenClip_Clips"
    candidate = output_parent / base_name
    if not candidate.exists():
        return candidate
    suffix = 2
    while True:
        next_candidate = output_parent / f"{base_name}_{suffix}"
        if not next_candidate.exists():
            return next_candidate
        suffix += 1


def safe_clip_filename(clip: dict[str, object]) -> str:
    rank = max(0, int(clip.get("rank", 0)))
    score = max(0, int(clip.get("score", 0)))
    title = _slug(str(clip.get("title", "clip")))
    return f"{rank:02d}_score{score}_{title}.mp4"


def safe_audio_filename(clip: dict[str, object]) -> str:
    rank = max(0, int(clip.get("rank", 0)))
    score = max(0, int(clip.get("score", 0)))
    title = _slug(str(clip.get("title", "clip")))
    return f"{rank:02d}_score{score}_{title}.wav"


def export_clip_pack(
    source_video: str | Path,
    clips: Iterable[dict[str, object]],
    output_parent: str | Path | None = None,
    ffmpeg_exe: str | Path | None = None,
    runner: Callable[[list[str]], subprocess.CompletedProcess] | None = None,
) -> ClipPackResult:
    source_video = Path(source_video)
    clip_list = list(clips)
    if not clip_list:
        raise ValueError("No clips selected for export.")

    output_parent = Path(output_parent) if output_parent is not None else source_video.parent
    output_parent.mkdir(parents=True, exist_ok=True)
    output_folder = build_clip_pack_folder(source_video, output_parent)
    output_folder.mkdir(parents=True, exist_ok=False)

    ffmpeg = str(ffmpeg_exe or find_ffmpeg_exe())
    run = runner or _run_ffmpeg_command
    clip_files: list[Path] = []
    for clip in clip_list:
        output_path = _unique_file_path(output_folder / safe_clip_filename(clip))
        command = build_ffmpeg_clip_command(ffmpeg, source_video, clip, output_path)
        completed = run(command)
        if completed.returncode != 0:
            message = getattr(completed, "stderr", "") or getattr(completed, "stdout", "")
            raise RuntimeError(f"FFmpeg failed while exporting {output_path.name}: {message}".strip())
        clip_files.append(output_path)

    rows = export_clip_pack_rows(source_video, clip_list, clip_files)
    json_path = output_folder / "clips.json"
    csv_path = output_folder / "clips.csv"
    summary_path = output_folder / "clips_summary.txt"
    _write_json_metadata(json_path, source_video, rows)
    _write_csv_metadata(csv_path, rows)
    _write_summary(summary_path, source_video, rows)
    return ClipPackResult(
        folder=output_folder,
        clip_files=clip_files,
        json_path=json_path,
        csv_path=csv_path,
        summary_path=summary_path,
    )


def export_audio_pack(
    source_video: str | Path,
    clips: Iterable[dict[str, object]],
    output_parent: str | Path | None = None,
    ffmpeg_exe: str | Path | None = None,
    runner: Callable[[list[str]], subprocess.CompletedProcess] | None = None,
) -> AudioPackResult:
    source_video = Path(source_video)
    clip_list = list(clips)
    if not clip_list:
        raise ValueError("No clips selected for audio export.")

    output_parent = Path(output_parent) if output_parent is not None else source_video.parent
    output_parent.mkdir(parents=True, exist_ok=True)
    output_folder = _build_pack_folder(source_video, output_parent, "Audio")
    output_folder.mkdir(parents=True, exist_ok=False)

    ffmpeg = str(ffmpeg_exe or find_ffmpeg_exe())
    run = runner or _run_ffmpeg_command
    audio_files: list[Path] = []
    for clip in clip_list:
        output_path = _unique_file_path(output_folder / safe_audio_filename(clip))
        command = build_ffmpeg_audio_command(ffmpeg, source_video, clip, output_path)
        completed = run(command)
        if completed.returncode != 0:
            message = getattr(completed, "stderr", "") or getattr(completed, "stdout", "")
            raise RuntimeError(f"FFmpeg failed while exporting {output_path.name}: {message}".strip())
        audio_files.append(output_path)

    rows = export_clip_pack_rows(source_video, clip_list, audio_files)
    json_path = output_folder / "audio_clips.json"
    csv_path = output_folder / "audio_clips.csv"
    summary_path = output_folder / "audio_clips_summary.txt"
    _write_json_metadata(json_path, source_video, rows)
    _write_csv_metadata(csv_path, rows)
    _write_summary(summary_path, source_video, rows, heading="OpenClip Audio-only WAV export")
    return AudioPackResult(
        folder=output_folder,
        audio_files=audio_files,
        json_path=json_path,
        csv_path=csv_path,
        summary_path=summary_path,
    )


def export_clip_pack_rows(
    source_video: str | Path,
    clips: Iterable[dict[str, object]],
    clip_files: Iterable[Path],
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for clip, output_file in zip(clips, clip_files):
        rows.append(
            {
                "rank": int(clip.get("rank", 0)),
                "score": int(clip.get("score", 0)),
                "title": str(clip.get("title", "")),
                "start": float(clip.get("start", 0)),
                "end": float(clip.get("end", 0)),
                "duration": float(clip.get("duration", float(clip.get("end", 0)) - float(clip.get("start", 0)))),
                "output_file": Path(output_file).name,
                "source": str(source_video),
                "reason": str(clip.get("reason", "")),
                "transcript": str(clip.get("transcript", "")),
            }
        )
    return rows


def build_ffmpeg_clip_command(
    ffmpeg_exe: str | Path,
    source_video: str | Path,
    clip: dict[str, object],
    output_path: str | Path,
) -> list[str]:
    start = float(clip.get("start", 0))
    end = float(clip.get("end", 0))
    duration = max(0.0, end - start)
    if duration <= 0:
        raise ValueError(f"Clip #{clip.get('rank', '?')} has an invalid export range.")
    return [
        str(ffmpeg_exe),
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        _format_seconds(start),
        "-i",
        str(source_video),
        "-t",
        _format_seconds(duration),
        "-map",
        "0:v:0",
        "-map",
        "0:a?",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "18",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        str(output_path),
    ]


def build_ffmpeg_audio_command(
    ffmpeg_exe: str | Path,
    source_video: str | Path,
    clip: dict[str, object],
    output_path: str | Path,
) -> list[str]:
    start = float(clip.get("start", 0))
    end = float(clip.get("end", 0))
    duration = max(0.0, end - start)
    if duration <= 0:
        raise ValueError(f"Clip #{clip.get('rank', '?')} has an invalid audio export range.")
    return [
        str(ffmpeg_exe),
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        _format_seconds(start),
        "-i",
        str(source_video),
        "-t",
        _format_seconds(duration),
        "-vn",
        "-map",
        "0:a:0",
        "-ac",
        "2",
        "-ar",
        "48000",
        "-c:a",
        "pcm_s16le",
        str(output_path),
    ]


def find_ffmpeg_exe() -> Path:
    configured = os.environ.get("OPENCLIP_FFMPEG")
    if configured and Path(configured).exists():
        return Path(configured)

    bundled = _imageio_ffmpeg_exe()
    if bundled is not None:
        return bundled

    discovered = shutil.which("ffmpeg")
    if discovered:
        return Path(discovered)

    raise RuntimeError(
        "FFmpeg was not found. Install FFmpeg, set OPENCLIP_FFMPEG, or rebuild OpenClip with bundled FFmpeg support."
    )


def _run_ffmpeg_command(command: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(command, capture_output=True, text=True, check=False, creationflags=_creation_flags())


def _imageio_ffmpeg_exe() -> Path | None:
    try:
        import imageio_ffmpeg
    except ImportError:
        return None
    path = Path(imageio_ffmpeg.get_ffmpeg_exe())
    return path if path.exists() else None


def _write_json_metadata(path: Path, source_video: Path, rows: list[dict[str, object]]) -> None:
    payload = {
        "source": str(source_video),
        "clip_count": len(rows),
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "clips": rows,
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _write_csv_metadata(path: Path, rows: list[dict[str, object]]) -> None:
    fieldnames = ["rank", "score", "title", "start", "end", "duration", "output_file", "source", "reason", "transcript"]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _write_summary(path: Path, source_video: Path, rows: list[dict[str, object]], heading: str = "OpenClip Export") -> None:
    lines = [
        heading,
        f"Source: {source_video}",
        f"Clip count: {len(rows)}",
        "",
    ]
    for row in rows:
        lines.extend(
            [
                f"#{row['rank']} Score {row['score']} - {row['title']}",
                f"Time: {row['start']:.3f}s - {row['end']:.3f}s ({row['duration']:.3f}s)",
                f"File: {row['output_file']}",
                f"Reason: {row['reason']}",
                "",
            ]
        )
    path.write_text("\n".join(lines), encoding="utf-8")


def _safe_folder_stem(value: str) -> str:
    return re.sub(r"[<>:\"/\\|?*]+", "-", value).strip(" .") or "video"


def _build_pack_folder(source_video: Path, output_parent: Path, label: str) -> Path:
    base_name = f"{_safe_folder_stem(source_video.stem)}_OpenClip_{label}"
    candidate = output_parent / base_name
    if not candidate.exists():
        return candidate
    suffix = 2
    while True:
        next_candidate = output_parent / f"{base_name}_{suffix}"
        if not next_candidate.exists():
            return next_candidate
        suffix += 1


def _slug(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    lowered = normalized.lower()
    slug = re.sub(r"[^a-z0-9]+", "-", lowered).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)
    return (slug or "clip")[:60].strip("-") or "clip"


def _unique_file_path(path: Path) -> Path:
    if not path.exists():
        return path
    suffix = 2
    while True:
        candidate = path.with_name(f"{path.stem}_{suffix}{path.suffix}")
        if not candidate.exists():
            return candidate
        suffix += 1


def _format_seconds(seconds: float) -> str:
    return f"{max(0.0, float(seconds)):.3f}"


def _creation_flags() -> int:
    if os.name == "nt":
        return getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return 0
