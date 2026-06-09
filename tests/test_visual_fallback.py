from openclip.visual_fallback import build_visual_fallback_clips_from_samples


def test_visual_fallback_builds_ranked_motion_clips_from_samples():
    clips = build_visual_fallback_clips_from_samples(
        samples=[
            (10.0, 0.1),
            (60.0, 0.9),
            (70.0, 0.8),
            (200.0, 0.7),
        ],
        duration_seconds=240.0,
        clip_seconds=30.0,
        top=2,
    )

    assert len(clips) == 2
    assert clips[0].rank == 1
    assert clips[0].duration <= 30.0
    assert clips[0].detection_source == "Motion Spike"
    assert clips[0].content_type == "Highlight"
    assert "visual motion" in clips[0].reason.lower()
    assert clips[0].transcript.startswith("No usable speech transcript")
    assert clips[0].clip_id.startswith("clip_")


def test_visual_fallback_returns_timeline_windows_when_no_samples_exist():
    clips = build_visual_fallback_clips_from_samples(
        samples=[],
        duration_seconds=480.0,
        clip_seconds=30.0,
        top=3,
    )

    assert len(clips) == 3
    assert [clip.rank for clip in clips] == [1, 2, 3]
    assert all(clip.detection_source == "Visual Distinction" for clip in clips)
    assert all("fallback review window" in clip.reason.lower() for clip in clips)
