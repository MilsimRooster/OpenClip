import sys
from pathlib import Path

from openclip.resolve_launcher import (
    HANDOFF_RUN_FLAG,
    HandoffRunResult,
    build_python_command,
    resolve_python_executable,
    run_resolve_handoff,
)


def test_resolve_python_executable_prefers_python_when_running_pythonw(tmp_path: Path, monkeypatch):
    pythonw = tmp_path / "pythonw.exe"
    python = tmp_path / "python.exe"
    pythonw.write_text("", encoding="utf-8")
    python.write_text("", encoding="utf-8")
    monkeypatch.setattr(sys, "executable", str(pythonw))

    assert resolve_python_executable() == python


def test_resolve_python_executable_uses_real_python_when_app_is_frozen(tmp_path: Path, monkeypatch):
    openclip_exe = tmp_path / "OpenClip.exe"
    python = tmp_path / "python.exe"
    openclip_exe.write_text("", encoding="utf-8")
    python.write_text("", encoding="utf-8")
    monkeypatch.setattr(sys, "executable", str(openclip_exe))
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr("openclip.resolve_launcher._common_python_paths", lambda: [python])
    monkeypatch.setattr("openclip.resolve_launcher.shutil.which", lambda _name: None)

    assert resolve_python_executable() == python


def test_build_python_command_runs_handoff_script_with_console_python(tmp_path: Path, monkeypatch):
    python = tmp_path / "python.exe"
    script = tmp_path / "handoff.py"
    monkeypatch.setattr("openclip.resolve_launcher.resolve_python_executable", lambda: python)

    assert build_python_command(script) == [str(python), str(script)]


def test_build_python_command_uses_packaged_runner_when_frozen(tmp_path: Path, monkeypatch):
    openclip_exe = tmp_path / "OpenClip.exe"
    script = tmp_path / "handoff.py"
    openclip_exe.write_text("", encoding="utf-8")
    monkeypatch.setattr(sys, "executable", str(openclip_exe))
    monkeypatch.setattr(sys, "frozen", True, raising=False)

    assert build_python_command(script) == [str(openclip_exe), HANDOFF_RUN_FLAG, str(script)]


def test_run_resolve_handoff_retries_until_script_succeeds(tmp_path: Path):
    script = tmp_path / "handoff.py"
    script.write_text("print('ok')", encoding="utf-8")
    attempts = []

    def fake_runner(command, cwd):
        attempts.append((command, cwd))
        if len(attempts) == 1:
            return HandoffRunResult(returncode=1, stdout="", stderr="DaVinci Resolve is not running")
        return HandoffRunResult(returncode=0, stdout="OpenClip Resolve handoff complete", stderr="")

    result = run_resolve_handoff(
        script,
        ensure_resolve=lambda: None,
        runner=fake_runner,
        sleeper=lambda _seconds: None,
        attempts=2,
    )

    assert result.returncode == 0
    assert len(attempts) == 2


def test_run_resolve_handoff_uses_configured_retry_delay(tmp_path: Path):
    script = tmp_path / "handoff.py"
    script.write_text("print('ok')", encoding="utf-8")
    sleeps = []
    attempts = []

    def fake_runner(command, cwd):
        attempts.append((command, cwd))
        if len(attempts) == 1:
            return HandoffRunResult(returncode=1, stdout="", stderr="DaVinci Resolve is not running")
        return HandoffRunResult(returncode=0, stdout="OpenClip Resolve handoff complete", stderr="")

    result = run_resolve_handoff(
        script,
        ensure_resolve=lambda: None,
        runner=fake_runner,
        sleeper=sleeps.append,
        attempts=2,
        retry_delay_seconds=5,
    )

    assert result.ok
    assert sleeps == [5]
