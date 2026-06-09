from openclip.selection import filter_analysis_payload, selected_clip_indexes


def test_selected_clip_indexes_returns_checked_clip_indexes():
    values = [False, True, False, True]

    assert selected_clip_indexes(values) == [1, 3]


def test_filter_analysis_payload_uses_selected_clips_and_preserves_metadata():
    payload = {
        "source": "source.mp4",
        "settings": {"top": 3},
        "clips": [
            {"rank": 1, "title": "First"},
            {"rank": 2, "title": "Second"},
            {"rank": 3, "title": "Third"},
        ],
    }

    filtered = filter_analysis_payload(payload, [0, 2])

    assert filtered["source"] == "source.mp4"
    assert filtered["settings"] == {"top": 3}
    assert filtered["clips"] == [
        {"rank": 1, "title": "First"},
        {"rank": 3, "title": "Third"},
    ]


def test_filter_analysis_payload_defaults_to_all_clips_when_none_selected():
    payload = {
        "source": "source.mp4",
        "clips": [{"rank": 1}, {"rank": 2}],
    }

    filtered = filter_analysis_payload(payload, [])

    assert filtered["clips"] == [{"rank": 1}, {"rank": 2}]
