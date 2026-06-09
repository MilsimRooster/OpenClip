from __future__ import annotations

import importlib
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable

from openclip.assets import app_asset_path


VLC_ENV_DIR = "OPENCLIP_VLC_DIR"
_DLL_DIRECTORY_HANDLES: list[Any] = []
_RUNTIME: "VlcRuntime | None" = None


@dataclass(frozen=True)
class VlcRuntime:
    module: Any
    directory: Path | None


def _valid_vlc_dir(path: Path) -> bool:
    return (path / "libvlc.dll").exists() and (path / "plugins").exists()


def default_vlc_search_dirs() -> list[Path]:
    candidates: list[Path] = []
    for relative in ("vlc/libvlc.dll", "vendor/vlc/libvlc.dll"):
        asset = app_asset_path(relative)
        if asset is not None:
            candidates.append(asset.parent)

    program_files = [
        os.environ.get("ProgramFiles"),
        os.environ.get("ProgramFiles(x86)"),
        os.environ.get("LOCALAPPDATA"),
    ]
    for base in program_files:
        if not base:
            continue
        path = Path(base)
        if path.name.lower() == "local":
            candidates.append(path / "Programs" / "VideoLAN" / "VLC")
        else:
            candidates.append(path / "VideoLAN" / "VLC")
    return candidates


def find_vlc_runtime_dir(search_dirs: Iterable[Path] | None = None) -> Path | None:
    env_path = os.environ.get(VLC_ENV_DIR)
    if env_path:
        candidate = Path(env_path)
        if _valid_vlc_dir(candidate):
            return candidate

    for candidate in search_dirs if search_dirs is not None else default_vlc_search_dirs():
        candidate = Path(candidate)
        if _valid_vlc_dir(candidate):
            return candidate
    return None


def configure_vlc_environment(
    vlc_dir: Path,
    add_dll_directory: Callable[[str], Any] | None = None,
) -> None:
    vlc_dir = Path(vlc_dir)
    if not _valid_vlc_dir(vlc_dir):
        raise RuntimeError(f"VLC runtime is incomplete: {vlc_dir}")

    add_directory = add_dll_directory or getattr(os, "add_dll_directory", None)
    if add_directory is not None:
        handle = add_directory(str(vlc_dir))
        if handle is not None:
            _DLL_DIRECTORY_HANDLES.append(handle)

    path_entries = os.environ.get("PATH", "").split(os.pathsep) if os.environ.get("PATH") else []
    if str(vlc_dir) not in path_entries:
        os.environ["PATH"] = str(vlc_dir) + os.pathsep + os.environ.get("PATH", "")

    os.environ["VLC_PLUGIN_PATH"] = str(vlc_dir / "plugins")
    os.environ["PYTHON_VLC_LIB_PATH"] = str(vlc_dir / "libvlc.dll")
    os.environ["PYTHON_VLC_MODULE_PATH"] = str(vlc_dir / "plugins")


def load_vlc_runtime() -> VlcRuntime | None:
    global _RUNTIME
    if _RUNTIME is not None:
        return _RUNTIME

    vlc_dir = find_vlc_runtime_dir()
    if vlc_dir is not None:
        configure_vlc_environment(vlc_dir)

    try:
        module = importlib.import_module("vlc")
    except Exception:
        return None

    try:
        instance = module.Instance("--quiet", "--no-video-title-show")
        if instance is None:
            return None
    except Exception:
        return None

    _RUNTIME = VlcRuntime(module=module, directory=vlc_dir)
    return _RUNTIME


def vlc_runtime_available() -> bool:
    return load_vlc_runtime() is not None


def frozen_vlc_data_source() -> tuple[str, str] | None:
    source = Path(__file__).resolve().parent.parent / "vendor" / "vlc"
    if source.exists():
        return str(source), "vlc"
    return None
