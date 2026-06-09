from pathlib import Path

from openclip.app_entry import HANDOFF_RUN_FLAG, main


def test_main_runs_resolve_script_mode_without_gui_import(tmp_path: Path, monkeypatch):
    script = tmp_path / "handoff.py"
    script.write_text("print('handoff')", encoding="utf-8")
    calls = []

    def fake_run_path(path, run_name):
        calls.append((Path(path), run_name))
        return {}

    monkeypatch.setattr("openclip.app_entry.runpy.run_path", fake_run_path)

    assert main([HANDOFF_RUN_FLAG, str(script)]) == 0
    assert calls == [(script, "__main__")]


def test_main_reports_resolve_script_failures_without_raising(tmp_path: Path, monkeypatch, capsys):
    script = tmp_path / "handoff.py"
    script.write_text("raise RuntimeError('Resolve is waking up')", encoding="utf-8")

    def fake_run_path(path, run_name):
        raise RuntimeError("DaVinci Resolve is not running or scripting is disabled.")

    monkeypatch.setattr("openclip.app_entry.runpy.run_path", fake_run_path)

    assert main([HANDOFF_RUN_FLAG, str(script)]) == 1
    captured = capsys.readouterr()
    assert "OpenClip Resolve handoff failed" in captured.err
    assert "DaVinci Resolve is not running" in captured.err


def test_main_logs_resolve_script_failures_when_stderr_is_unavailable(
    tmp_path: Path, monkeypatch
):
    script = tmp_path / "handoff.py"
    script.write_text("raise RuntimeError('Resolve is waking up')", encoding="utf-8")

    def fake_run_path(path, run_name):
        raise RuntimeError("DaVinci Resolve is not running or scripting is disabled.")

    monkeypatch.setattr("openclip.app_entry.runpy.run_path", fake_run_path)
    monkeypatch.setattr("sys.stderr", None)

    assert main([HANDOFF_RUN_FLAG, str(script)]) == 1
    log_path = tmp_path / "handoff.openclip-runner-error.log"
    assert "OpenClip Resolve handoff failed" in log_path.read_text(encoding="utf-8")
