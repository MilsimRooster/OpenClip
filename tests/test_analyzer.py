import json
from pathlib import Path

from openclip.analyzer import analyze_transcript_file


def test_analyze_transcript_file_writes_ranked_json(tmp_path: Path):
    transcript = tmp_path / "sample.transcript.json"
    output = tmp_path / "sample.analysis.json"
    transcript.write_text(
        json.dumps(
            {
                "source": "sample.mp4",
                "segments": [
                    {"start": 0, "end": 10, "text": "Here is the background."},
                    {"start": 10, "end": 30, "text": "Do this first if you want a cleaner result."},
                    {"start": 30, "end": 48, "text": "Then check whether the output improved."},
                ],
            }
        ),
        encoding="utf-8",
    )

    result = analyze_transcript_file(transcript, output, top=3, min_seconds=20, max_seconds=60)

    assert output.exists()
    saved = json.loads(output.read_text(encoding="utf-8"))
    assert saved["source"] == "sample.mp4"
    assert saved["clips"][0]["rank"] == 1
    assert saved["clips"][0]["score"] == result.clips[0].score
    assert saved["clips"][0]["clip_id"]
    assert saved["clips"][0]["confidence"] == saved["clips"][0]["score"]
    assert saved["clips"][0]["detection_source"]
    assert saved["clips"][0]["content_type"]
    assert saved["clips"][0]["selection_reason"] == saved["clips"][0]["reason"]
