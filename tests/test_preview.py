from openclip.preview import clip_duration, preview_size_for_width, slider_to_seconds


def test_clip_duration_never_goes_negative():
    assert clip_duration({"start": 10, "end": 20}) == 10
    assert clip_duration({"start": 20, "end": 10}) == 0


def test_slider_to_seconds_maps_local_position_to_source_time():
    clip = {"start": 100, "end": 160}

    assert slider_to_seconds(clip, 0) == 100
    assert slider_to_seconds(clip, 30) == 130
    assert slider_to_seconds(clip, 999) == 160


def test_preview_size_for_width_fills_card_at_video_aspect():
    assert preview_size_for_width(440) == (440, 248)
    assert preview_size_for_width(120) == (320, 180)
