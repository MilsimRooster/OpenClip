import json
from pathlib import Path

from openclip.resolve_handoff import write_resolve_handoff_script


def test_write_resolve_handoff_script_contains_ranked_subclips(tmp_path: Path):
    analysis = tmp_path / "analysis.json"
    script = tmp_path / "openclip_resolve_handoff.py"
    source = tmp_path / "source.mp4"
    analysis.write_text(
        json.dumps(
            {
                "source": str(source),
                "clips": [
                    {
                        "rank": 1,
                        "title": "Do This First",
                        "start": 10.0,
                        "end": 42.0,
                        "score": 88,
                        "clip_id": "clip_00-10_to_00-42",
                        "detection_source": "Speech Activity",
                        "content_type": "Hook",
                        "type": "actionable_advice",
                        "reason": "Clear actionable sequence.",
                        "transcript": "Do this first.",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    write_resolve_handoff_script(analysis, script, frame_rate=30)

    text = script.read_text(encoding="utf-8")
    assert "OpenClip - source" in text
    assert "startFrame" in text
    assert "endFrame" in text
    assert "Score 88" in text
    assert "clip_00-10_to_00-42" in text
    assert "Speech Activity" in text
    assert "Hook" in text


def test_write_resolve_handoff_script_appends_each_candidate_explicitly(tmp_path: Path):
    analysis = tmp_path / "analysis.json"
    script = tmp_path / "openclip_resolve_handoff.py"
    source = tmp_path / "source.mp4"
    analysis.write_text(
        json.dumps(
            {
                "source": str(source),
                "clips": [
                    {
                        "rank": 1,
                        "title": "First Clip",
                        "start": 10.0,
                        "end": 20.0,
                        "score": 90,
                        "reason": "Good.",
                        "transcript": "First.",
                    },
                    {
                        "rank": 2,
                        "title": "Second Clip",
                        "start": 40.0,
                        "end": 55.0,
                        "score": 80,
                        "reason": "Also good.",
                        "transcript": "Second.",
                    },
                ],
            }
        ),
        encoding="utf-8",
    )

    write_resolve_handoff_script(analysis, script, frame_rate=30)

    text = script.read_text(encoding="utf-8")
    assert "CreateEmptyTimeline" in text
    assert "TIMELINE_NAME" in text
    assert "time.strftime" in text
    assert "SetCurrentTimeline(timeline)" in text
    assert "AppendToTimeline" in text
    assert '"media": SOURCE_PATH' in text
    assert "detect_source_fps(source_item)" in text
    assert "startSeconds" in text
    assert "CreateTimelineFromClips" not in text
    assert '"startFrame": clip["startFrame"]' not in text
    assert '"endFrame": clip["endFrame"]' not in text
