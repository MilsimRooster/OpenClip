from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlparse

from openclip.clip_export import find_ffmpeg_exe


_AUTO_FFMPEG = object()


@dataclass(frozen=True)
class UrlImportResult:
    path: Path
    title: str
    source_url: str


def is_supported_video_url(url: str) -> bool:
    parsed = urlparse(url.strip())
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def build_ytdlp_options(
    download_root: str | Path,
    progress_hook: Callable[[dict[str, Any]], None] | None = None,
    ffmpeg_location: str | Path | None = _AUTO_FFMPEG,
) -> dict[str, Any]:
    options: dict[str, Any] = {
        "paths": {"home": str(Path(download_root))},
        "outtmpl": {
            "default": "%(title).180B [%(id)s]/%(title).180B [%(id)s].%(ext)s",
        },
        "format": "bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]/bv*+ba/b",
        "merge_output_format": "mp4",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "windowsfilenames": True,
    }
    if progress_hook is not None:
        options["progress_hooks"] = [progress_hook]
    if ffmpeg_location is not None:
        resolved = _resolve_ffmpeg_location(ffmpeg_location)
        if resolved is not None:
            options["ffmpeg_location"] = str(resolved)
    return options


def download_video_from_url(
    url: str,
    download_root: str | Path,
    downloader_factory: Callable[[dict[str, Any]], Any] | None = None,
    progress_hook: Callable[[dict[str, Any]], None] | None = None,
    ffmpeg_location: str | Path | None = _AUTO_FFMPEG,
) -> UrlImportResult:
    normalized_url = url.strip()
    if not is_supported_video_url(normalized_url):
        raise ValueError("Enter a public video URL that starts with http:// or https://.")

    root = Path(download_root)
    root.mkdir(parents=True, exist_ok=True)
    options = build_ytdlp_options(root, progress_hook=progress_hook, ffmpeg_location=ffmpeg_location)
    factory = downloader_factory or _default_downloader_factory
    with factory(options) as downloader:
        info = downloader.extract_info(normalized_url, download=True)
        video_info = _single_video_info(info)
        downloaded_path = _find_downloaded_mp4(video_info, root, downloader)

    return UrlImportResult(
        path=downloaded_path,
        title=str(video_info.get("title") or downloaded_path.stem),
        source_url=str(video_info.get("webpage_url") or normalized_url),
    )


def _default_downloader_factory(options: dict[str, Any]) -> Any:
    try:
        import yt_dlp
    except ImportError as exc:
        raise RuntimeError("yt-dlp is not installed. Install yt-dlp to import videos from URLs.") from exc
    return yt_dlp.YoutubeDL(options)


def _resolve_ffmpeg_location(ffmpeg_location: str | Path | object) -> Path | None:
    if ffmpeg_location is _AUTO_FFMPEG:
        try:
            ffmpeg_location = find_ffmpeg_exe()
        except Exception:
            return None
    path = Path(ffmpeg_location)
    if path.suffix.lower() == ".exe":
        return path
    return path


def _single_video_info(info: dict[str, Any]) -> dict[str, Any]:
    entries = info.get("entries")
    if isinstance(entries, list) and entries:
        first = entries[0]
        if isinstance(first, dict):
            return first
    return info


def _find_downloaded_mp4(info: dict[str, Any], root: Path, downloader: Any) -> Path:
    for path in _requested_download_paths(info):
        if path.exists() and path.suffix.lower() == ".mp4":
            return path

    prepared = Path(downloader.prepare_filename(info))
    candidates = [prepared]
    if prepared.suffix.lower() != ".mp4":
        candidates.append(prepared.with_suffix(".mp4"))
    for candidate in candidates:
        if candidate.exists() and candidate.suffix.lower() == ".mp4":
            return candidate

    existing_mp4s = sorted(root.rglob("*.mp4"), key=lambda item: item.stat().st_mtime, reverse=True)
    if existing_mp4s:
        return existing_mp4s[0]
    raise RuntimeError("The URL import finished, but no MP4 file was created.")


def _requested_download_paths(info: dict[str, Any]) -> list[Path]:
    paths: list[Path] = []
    downloads = info.get("requested_downloads")
    if isinstance(downloads, list):
        for item in downloads:
            if not isinstance(item, dict):
                continue
            for key in ("filepath", "filename", "_filename"):
                value = item.get(key)
                if value:
                    paths.append(Path(value))
    return paths
