from openclip.review import (
    apply_review_bounds,
    apply_review_title,
    build_review_payload,
    exportable_review_clips,
    prepare_review_clips,
    reject_review_clip,
    sort_review_clips,
    toggle_review_favorite,
)


def test_prepare_review_clips_adds_review_state_without_mutating_source():
    source = [{"clip_id": "clip_00-00_to_00-30", "title": "First"}]

    prepared = prepare_review_clips(source)

    assert prepared[0]["export_selected"] is True
    assert prepared[0]["favorite"] is False
    assert prepared[0]["rejected"] is False
    assert "export_selected" not in source[0]


def test_reject_review_clip_deselects_clip_for_export():
    clip = prepare_review_clips([{"clip_id": "clip_a", "title": "First"}])[0]

    rejected = reject_review_clip(clip, rejected=True)

    assert rejected["rejected"] is True
    assert rejected["export_selected"] is False


def test_apply_review_title_and_bounds_update_export_metadata():
    clip = prepare_review_clips(
        [{"clip_id": "clip_00-10_to_00-40", "title": "Original", "start": 10.0, "end": 40.0}]
    )[0]

    renamed = apply_review_title(clip, "Better Moment")
    trimmed = apply_review_bounds(renamed, start=12.5, end=34.0)

    assert trimmed["title"] == "Better Moment"
    assert trimmed["start"] == 12.5
    assert trimmed["end"] == 34.0
    assert trimmed["duration"] == 21.5
    assert trimmed["clip_id"] == "clip_00-12_to_00-34"


def test_apply_review_bounds_rejects_invalid_range():
    clip = prepare_review_clips([{"clip_id": "clip_a", "start": 10.0, "end": 20.0}])[0]

    try:
        apply_review_bounds(clip, start=20.0, end=10.0)
    except ValueError as exc:
        assert "End time must be after start time" in str(exc)
    else:
        raise AssertionError("expected invalid review range to fail")


def test_apply_review_bounds_rejects_out_of_source_range():
    clip = prepare_review_clips([{"clip_id": "clip_a", "start": 10.0, "end": 20.0}])[0]

    try:
        apply_review_bounds(clip, start=-1.0, end=10.0, source_duration=30.0)
    except ValueError as exc:
        assert "negative" in str(exc)
    else:
        raise AssertionError("expected negative start to fail")

    try:
        apply_review_bounds(clip, start=10.0, end=40.0, source_duration=30.0)
    except ValueError as exc:
        assert "source video length" in str(exc)
    else:
        raise AssertionError("expected overlong trim to fail")


def test_sort_review_clips_supports_creator_review_modes():
    clips = prepare_review_clips(
        [
            {"clip_id": "a", "start": 40.0, "duration": 10.0, "confidence": 40, "title": "A"},
            {"clip_id": "b", "start": 10.0, "duration": 30.0, "confidence": 90, "title": "B"},
        ]
    )
    clips[0] = toggle_review_favorite(clips[0])

    assert [clip["clip_id"] for clip in sort_review_clips(clips, "Confidence")] == ["b", "a"]
    assert [clip["clip_id"] for clip in sort_review_clips(clips, "Duration")] == ["b", "a"]
    assert [clip["clip_id"] for clip in sort_review_clips(clips, "Timeline Position")] == ["b", "a"]
    assert [clip["clip_id"] for clip in sort_review_clips(clips, "Favorites")] == ["a", "b"]


def test_exportable_review_clips_excludes_rejected_and_unselected_clips():
    clips = prepare_review_clips(
        [
            {"clip_id": "a", "title": "A"},
            {"clip_id": "b", "title": "B"},
            {"clip_id": "c", "title": "C"},
        ]
    )
    clips[1]["export_selected"] = False
    clips[2] = reject_review_clip(clips[2])

    exportable = exportable_review_clips(clips)

    assert [clip["clip_id"] for clip in exportable] == ["a"]


def test_exportable_review_clips_can_return_empty_when_all_clips_are_rejected():
    clips = prepare_review_clips([{"clip_id": "a", "title": "A"}])
    clips[0] = reject_review_clip(clips[0])

    assert exportable_review_clips(clips) == []


def test_build_review_payload_preserves_source_metadata_and_uses_review_order():
    payload = {"source": "source.mp4", "settings": {"top": 3}, "clips": []}
    clips = prepare_review_clips(
        [
            {"clip_id": "a", "title": "A", "export_selected": True},
            {"clip_id": "b", "title": "B", "export_selected": False},
        ]
    )

    reviewed = build_review_payload(payload, clips)

    assert reviewed["source"] == "source.mp4"
    assert reviewed["settings"] == {"top": 3}
    assert reviewed["clips"] == [{"clip_id": "a", "title": "A", "favorite": False}]
