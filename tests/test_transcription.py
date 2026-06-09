import sys
import types
from pathlib import Path

from openclip.transcription import configure_cuda_dll_paths, transcribe_with_faster_whisper


def test_transcriber_defaults_to_cpu_int8(monkeypatch):
    calls = {}

    class FakeSegment:
        start = 1.0
        end = 3.0
        text = " Do this first. "

    class FakeWhisperModel:
        def __init__(self, model_name, device, compute_type):
            calls["model_name"] = model_name
            calls["device"] = device
            calls["compute_type"] = compute_type

        def transcribe(self, path, vad_filter):
            calls["path"] = path
            calls["vad_filter"] = vad_filter
            return [FakeSegment()], None

    fake_module = types.SimpleNamespace(WhisperModel=FakeWhisperModel)
    monkeypatch.setitem(sys.modules, "faster_whisper", fake_module)

    segments = transcribe_with_faster_whisper(Path("video.mp4"), model_name="tiny")

    assert calls["device"] == "cpu"
    assert calls["compute_type"] == "int8"
    assert calls["vad_filter"] is True
    assert segments[0].text == "Do this first."


def test_configure_cuda_dll_paths_adds_resolve_runtime(monkeypatch, tmp_path: Path):
    resolve_dir = tmp_path / "DaVinci Resolve"
    resolve_dir.mkdir()
    (resolve_dir / "cublas64_12.dll").write_text("fake", encoding="utf-8")
    (resolve_dir / "cudnn64_9.dll").write_text("fake", encoding="utf-8")
    added = []

    monkeypatch.setattr("openclip.transcription.DEFAULT_RESOLVE_DIR", resolve_dir)
    monkeypatch.setattr("os.add_dll_directory", lambda path: added.append(Path(path)))
    monkeypatch.setenv("PATH", "original")

    found = configure_cuda_dll_paths()

    assert resolve_dir in found
    assert resolve_dir in added
