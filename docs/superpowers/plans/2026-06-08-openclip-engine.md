# OpenClip Engine Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a local-first OpenClip CLI that finds actionable short moments from MP4 transcript data and creates a DaVinci Resolve handoff.

**Architecture:** Keep the clip-finding logic independent from the editor UI. The engine reads transcript segments, creates complete-thought clip windows, scores them, writes an analysis JSON file, and can generate a Resolve Python handoff script that imports source media and appends ranked subclips.

**Tech Stack:** Python 3.11, pytest, optional FFmpeg/ffprobe, optional faster-whisper, DaVinci Resolve Studio scripting API.

---

### Task 1: Transcript Scoring Core

**Files:**
- Create: `openclip/models.py`
- Create: `openclip/scoring.py`
- Test: `tests/test_scoring.py`

- [ ] **Step 1: Write failing tests**

```python
from openclip.models import TranscriptSegment
from openclip.scoring import build_candidates, score_candidate


def test_build_candidates_groups_segments_into_duration_window():
    segments = [
        TranscriptSegment(start=0.0, end=8.0, text="Here is the setup."),
        TranscriptSegment(start=8.0, end=18.0, text="You should do this first."),
        TranscriptSegment(start=18.0, end=31.0, text="Then check the result."),
    ]

    candidates = build_candidates(segments, min_seconds=15, max_seconds=35)

    assert len(candidates) == 1
    assert candidates[0].start == 0.0
    assert candidates[0].end == 31.0


def test_score_candidate_rewards_actionable_language():
    candidate = build_candidates(
        [
            TranscriptSegment(start=0.0, end=12.0, text="Stop guessing and do this instead."),
            TranscriptSegment(start=12.0, end=30.0, text="First write down the problem, then test one fix."),
        ],
        min_seconds=20,
        max_seconds=40,
    )[0]

    scored = score_candidate(candidate)

    assert scored.score >= 70
    assert scored.clip_type == "actionable_advice"
    assert "actionable" in scored.reason.lower()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_scoring.py -v`
Expected: FAIL because `openclip.models` and `openclip.scoring` are missing.

- [ ] **Step 3: Implement minimal models and scoring**

Create dataclasses for transcript segments, candidate clips, and scored clips. Implement simple window grouping and transparent heuristic scoring.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_scoring.py -v`
Expected: PASS.

### Task 2: Analysis JSON

**Files:**
- Create: `openclip/analyzer.py`
- Test: `tests/test_analyzer.py`

- [ ] **Step 1: Write failing tests**

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_analyzer.py -v`
Expected: FAIL because `openclip.analyzer` is missing.

- [ ] **Step 3: Implement analysis serialization**

Read transcript JSON, create candidates, score/rank them, and write analysis JSON with source, generated time, settings, and clips.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_analyzer.py -v`
Expected: PASS.

### Task 3: Resolve Handoff

**Files:**
- Create: `openclip/resolve_handoff.py`
- Test: `tests/test_resolve_handoff.py`

- [ ] **Step 1: Write failing tests**

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_resolve_handoff.py -v`
Expected: FAIL because `openclip.resolve_handoff` is missing.

- [ ] **Step 3: Implement script generation**

Generate a standalone Resolve Python script that loads the Resolve API, creates or reuses a project, imports source media, creates a timeline from subclip frame ranges, and adds markers with score/reason metadata.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_resolve_handoff.py -v`
Expected: PASS.

### Task 4: CLI

**Files:**
- Create: `openclip/cli.py`
- Create: `openclip/__main__.py`
- Create: `README.md`
- Test: `tests/test_cli.py`

- [ ] **Step 1: Write failing tests**

Use pytest to call `python -m openclip analyze-transcript` and `python -m openclip resolve-handoff` against tiny fixture JSON files.

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_cli.py -v`
Expected: FAIL because CLI entrypoints are missing.

- [ ] **Step 3: Implement minimal CLI**

Support `analyze-transcript`, `resolve-handoff`, and documented future `analyze-mp4` placeholder behavior.

- [ ] **Step 4: Run all tests**

Run: `python -m pytest -v`
Expected: PASS.
