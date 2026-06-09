from __future__ import annotations

import logging
import os
import warnings
from pathlib import Path

from openclip.models import TranscriptSegment

DEFAULT_RESOLVE_DIR = Path(r"C:\Program Files\Blackmagic Design\DaVinci Resolve")
_DLL_DIRECTORY_HANDLES: list[object] = []


def transcribe_with_faster_whisper(
    video_path: str | Path,
    model_name: str = "base",
    device: str = "cpu",
    compute_type: str = "int8",
) -> list[TranscriptSegment]:
    configure_huggingface_quiet_mode()
    if device in {"cuda", "auto"}:
        configure_cuda_dll_paths()
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError(
            "faster-whisper is not installed. Install it or use a prebuilt transcript JSON."
        ) from exc

    model = WhisperModel(model_name, device=device, compute_type=compute_type)
    segments, _info = model.transcribe(str(video_path), vad_filter=True)
    return [
        TranscriptSegment(start=float(segment.start), end=float(segment.end), text=segment.text.strip())
        for segment in segments
        if segment.text.strip()
    ]


def configure_huggingface_quiet_mode() -> None:
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    warnings.filterwarnings(
        "ignore",
        message=".*huggingface_hub.*cache-system uses symlinks.*",
        category=UserWarning,
    )
    logging.getLogger("huggingface_hub").setLevel(logging.ERROR)


def configure_cuda_dll_paths() -> list[Path]:
    found: list[Path] = []
    for directory in _candidate_cuda_dirs():
        if _looks_like_cuda_runtime_dir(directory):
            _add_dll_directory(directory)
            found.append(directory)
    return found


def _candidate_cuda_dirs() -> list[Path]:
    candidates = [DEFAULT_RESOLVE_DIR]
    cuda_path = os.environ.get("CUDA_PATH")
    if cuda_path:
        candidates.append(Path(cuda_path) / "bin")
    candidates.extend(Path(r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA").glob(r"v*\bin"))
    unique: list[Path] = []
    for candidate in candidates:
        if candidate not in unique:
            unique.append(candidate)
    return unique


def _looks_like_cuda_runtime_dir(directory: Path) -> bool:
    return (directory / "cublas64_12.dll").exists() and (directory / "cudnn64_9.dll").exists()


def _add_dll_directory(directory: Path) -> None:
    path_text = str(directory)
    if hasattr(os, "add_dll_directory"):
        handle = os.add_dll_directory(path_text)
        _DLL_DIRECTORY_HANDLES.append(handle)
    current_path = os.environ.get("PATH", "")
    if path_text.lower() not in current_path.lower():
        os.environ["PATH"] = path_text + os.pathsep + current_path
