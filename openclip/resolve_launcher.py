from __future__ import annotations

import subprocess
import os
import shutil
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from openclip.app_entry import HANDOFF_RUN_FLAG

DEFAULT_RESOLVE_EXE = Path(r"C:\Program Files\Blackmagic Design\DaVinci Resolve\Resolve.exe")


@dataclass(frozen=True)
class HandoffRunResult:
    returncode: int
    stdout: str
    stderr: str

    @property
    def ok(self) -> bool:
        return self.returncode == 0

    @property
    def message(self) -> str:
        text = "\n".join(part for part in (self.stdout.strip(), self.stderr.strip()) if part)
        return text if text else f"Resolve handoff exited with code {self.returncode}"


def resolve_python_executable() -> Path:
    executable = Path(sys.executable)
    executable_name = executable.name.lower()
    if executable_name == "pythonw.exe":
        console_python = executable.with_name("python.exe")
        if console_python.exists():
            return console_python
    if executable_name in {"python.exe", "python3.exe"} and executable.exists():
        return executable
    if not getattr(sys, "frozen", False) and executable_name.startswith("python"):
        return executable
    discovered = _discover_external_python()
    if discovered is not None:
        return discovered
    raise RuntimeError(
        "OpenClip could not find a real Python interpreter for the DaVinci Resolve handoff. "
        "Set OPENCLIP_PYTHON to python.exe or install Python 3."
    )


def _discover_external_python() -> Path | None:
    configured = os.environ.get("OPENCLIP_PYTHON")
    if configured:
        path = Path(configured)
        if path.exists():
            return path
    for candidate in _common_python_paths():
        if candidate.exists():
            return candidate
    for name in ("python.exe", "python3.exe", "py.exe"):
        found = shutil.which(name)
        if not found:
            continue
        path = Path(found)
        if _is_windows_store_python_stub(path):
            continue
        return path
    return None


def _common_python_paths() -> list[Path]:
    roots = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Python",
        Path(os.environ.get("PROGRAMFILES", "")) / "Python",
        Path(os.environ.get("PROGRAMFILES(X86)", "")) / "Python",
    ]
    candidates: list[Path] = []
    for root in roots:
        if not root.exists():
            continue
        for python_dir in sorted(root.glob("Python3*"), reverse=True):
            candidates.append(python_dir / "python.exe")
    return candidates


def _is_windows_store_python_stub(path: Path) -> bool:
    return "windowsapps" in str(path).lower()


def build_python_command(script_path: str | Path) -> list[str]:
    if getattr(sys, "frozen", False):
        return [str(Path(sys.executable)), HANDOFF_RUN_FLAG, str(Path(script_path))]
    return [str(resolve_python_executable()), str(Path(script_path))]


def find_resolve_exe() -> Path:
    if DEFAULT_RESOLVE_EXE.exists():
        return DEFAULT_RESOLVE_EXE
    raise FileNotFoundError(f"DaVinci Resolve was not found at {DEFAULT_RESOLVE_EXE}")


def is_resolve_running() -> bool:
    completed = subprocess.run(
        ["tasklist", "/FI", "IMAGENAME eq Resolve.exe"],
        capture_output=True,
        text=True,
        creationflags=_creation_flags(),
        check=False,
    )
    return "Resolve.exe" in completed.stdout


def ensure_resolve_running(resolve_exe: str | Path | None = None) -> None:
    if is_resolve_running():
        return
    exe = Path(resolve_exe) if resolve_exe else find_resolve_exe()
    subprocess.Popen([str(exe)], creationflags=_creation_flags())


def run_resolve_handoff(
    script_path: str | Path,
    ensure_resolve: Callable[[], None] = ensure_resolve_running,
    runner: Callable[[list[str], Path], HandoffRunResult] | None = None,
    sleeper: Callable[[float], None] = time.sleep,
    attempts: int = 20,
    retry_delay_seconds: float = 5,
) -> HandoffRunResult:
    script_path = Path(script_path)
    ensure_resolve()
    if runner is None:
        runner = _run_handoff_command

    last_result = HandoffRunResult(returncode=1, stdout="", stderr="Resolve handoff did not run.")
    for attempt in range(max(1, attempts)):
        if attempt:
            sleeper(retry_delay_seconds)
        last_result = runner(build_python_command(script_path), script_path.parent)
        if last_result.ok:
            return last_result
        if not _looks_like_resolve_startup_error(last_result.message):
            return last_result
    return last_result


def _run_handoff_command(command: list[str], cwd: Path) -> HandoffRunResult:
    completed = subprocess.run(
        command,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        creationflags=_creation_flags(),
        check=False,
    )
    return HandoffRunResult(
        returncode=completed.returncode,
        stdout=completed.stdout,
        stderr=completed.stderr,
    )


def _looks_like_resolve_startup_error(message: str) -> bool:
    lowered = message.lower()
    return "resolve is not running" in lowered or "scripting is disabled" in lowered


def _creation_flags() -> int:
    if sys.platform.startswith("win"):
        return getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return 0
