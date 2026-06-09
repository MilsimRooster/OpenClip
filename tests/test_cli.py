import json
import subprocess
import sys
from pathlib import Path


def test_cli_analyze_transcript_writes_analysis(tmp_path: Path):
    transcript = tmp_path / "sample.transcript.json"
    output = tmp_path / "sample.analysis.json"
    transcript.write_text(
        json.dumps(
            {
                "source": "sample.mp4",
                "segments": [
                    {"start": 0, "end": 12, "text": "Stop doing it the messy way."},
                    {"start": 12, "end": 36, "text": "First test one clean fix, then check the result."},
                ],
            }
        ),
        encoding="utf-8",
    )

    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "openclip",
            "analyze-transcript",
            str(transcript),
            "-o",
            str(output),
            "--top",
            "5",
        ],
        cwd=Path.cwd(),
        text=True,
        capture_output=True,
        check=False,
    )

    assert completed.returncode == 0
    assert output.exists()
    assert "Wrote" in completed.stdout


def test_cli_resolve_handoff_writes_script(tmp_path: Path):
    analysis = tmp_path / "analysis.json"
    output = tmp_path / "handoff.py"
    analysis.write_text(
        json.dumps(
            {
                "source": "sample.mp4",
                "clips": [
                    {
                        "rank": 1,
                        "title": "Stop Doing It",
                        "start": 0,
                        "end": 30,
                        "duration": 30,
                        "score": 90,
                        "type": "actionable_advice",
                        "reason": "Actionable language.",
                        "transcript": "Stop doing it the messy way.",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "openclip",
            "resolve-handoff",
            str(analysis),
            "-o",
            str(output),
        ],
        cwd=Path.cwd(),
        text=True,
        capture_output=True,
        check=False,
    )

    assert completed.returncode == 0
    assert output.exists()
    assert "Resolve handoff" in completed.stdout


def test_cli_analyze_mp4_without_transcriber_exits_clearly(tmp_path: Path):
    video = tmp_path / "sample.mp4"
    output = tmp_path / "sample.analysis.json"
    video.write_bytes(b"fake mp4 bytes")

    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "openclip",
            "analyze-mp4",
            str(video),
            "-o",
            str(output),
            "--transcriber",
            "missing",
        ],
        cwd=Path.cwd(),
        text=True,
        capture_output=True,
        check=False,
    )

    assert completed.returncode == 2
    assert "Unknown transcriber" in completed.stderr
