from openclip.models import TranscriptSegment
from openclip.scoring import build_candidates, rank_candidates, score_candidate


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


def test_build_candidates_respects_30_second_cap():
    segments = [
        TranscriptSegment(start=0.0, end=12.0, text="Do this first."),
        TranscriptSegment(start=12.0, end=24.0, text="Then check the result."),
        TranscriptSegment(start=24.0, end=42.0, text="This should become another candidate."),
    ]

    candidates = build_candidates(segments, min_seconds=20, max_seconds=30)

    assert candidates
    assert all(candidate.duration <= 30 for candidate in candidates)


def test_build_candidates_caps_single_long_segment():
    candidates = build_candidates(
        [
            TranscriptSegment(
                start=10.0,
                end=76.0,
                text="Hey pal buddy ol pal.",
            ),
        ],
        min_seconds=20,
        max_seconds=30,
    )

    assert candidates
    assert candidates[0].start == 10.0
    assert candidates[0].end == 40.0
    assert candidates[0].duration == 30.0


def test_score_candidate_adds_phase_three_intelligence_metadata():
    candidate = build_candidates(
        [
            TranscriptSegment(start=0.0, end=8.0, text="Stop scrolling, this is the mistake."),
            TranscriptSegment(start=8.0, end=30.0, text="You need to do this first before you move on."),
        ],
        min_seconds=20,
        max_seconds=30,
    )[0]

    scored = score_candidate(candidate)
    payload = scored.to_dict()

    assert scored.clip_id == "clip_00-00_to_00-30"
    assert scored.detection_source == "Speech Activity"
    assert scored.content_type == "Hook"
    assert payload["clip_id"] == scored.clip_id
    assert payload["confidence"] == scored.score
    assert payload["selection_reason"] == scored.reason
    assert payload["detection_source"] == "Speech Activity"
    assert payload["content_type"] == "Hook"


def test_score_candidate_detects_pause_before_action():
    candidate = build_candidates(
        [
            TranscriptSegment(start=0.0, end=5.0, text="We wait for it."),
            TranscriptSegment(start=8.0, end=28.0, text="Now do this first and check the result."),
        ],
        min_seconds=20,
        max_seconds=30,
    )[0]

    scored = score_candidate(candidate)

    assert scored.detection_source == "Pause Before Action"
    assert "pause before action" in scored.reason.lower()


def test_rank_candidates_keeps_unique_clip_ids_after_sorting():
    candidates = build_candidates(
        [
            TranscriptSegment(start=0.0, end=25.0, text="Here is a normal moment with context."),
            TranscriptSegment(start=30.0, end=55.0, text="Stop doing it wrong and use this instead."),
        ],
        min_seconds=20,
        max_seconds=30,
    )

    ranked = rank_candidates(candidates, top=2)

    assert len({clip.clip_id for clip in ranked}) == len(ranked)
    assert all(clip.reason for clip in ranked)
