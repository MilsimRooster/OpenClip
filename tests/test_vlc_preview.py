from openclip.vlc_preview import (
    EmbeddedVlcClipPlayer,
    local_to_source_milliseconds,
    source_milliseconds_to_local_seconds,
    vlc_instance_args,
)


def test_local_to_source_milliseconds_clamps_to_clip_bounds():
    clip = {"start": 10.0, "end": 15.0}

    assert local_to_source_milliseconds(clip, -2.0) == 10_000
    assert local_to_source_milliseconds(clip, 2.5) == 12_500
    assert local_to_source_milliseconds(clip, 99.0) == 15_000


def test_source_milliseconds_to_local_seconds_clamps_to_clip_duration():
    clip = {"start": 10.0, "end": 15.0}

    assert source_milliseconds_to_local_seconds(clip, 8_000) == 0.0
    assert source_milliseconds_to_local_seconds(clip, 12_250) == 2.25
    assert source_milliseconds_to_local_seconds(clip, 18_000) == 5.0


def test_vlc_instance_args_enable_quiet_hardware_accelerated_preview():
    args = vlc_instance_args()

    assert "--quiet" in args
    assert "--no-video-title-show" in args
    assert "--avcodec-hw=any" in args


def test_vlc_instance_args_do_not_force_tiny_file_cache():
    args = vlc_instance_args()

    assert "--file-caching=80" not in args
    assert "--network-caching=80" not in args


def test_vlc_play_from_zero_does_not_schedule_a_delayed_seek():
    class FakeHost:
        def __init__(self):
            self.after_calls = []

        def after(self, delay, callback):
            self.after_calls.append((delay, callback))

    class FakePlayer:
        def __init__(self):
            self.play_count = 0

        def play(self):
            self.play_count += 1

    player = object.__new__(EmbeddedVlcClipPlayer)
    player.host_widget = FakeHost()
    player.player = FakePlayer()
    player.started = False
    player.attach = lambda: None

    player.play_from(0.0)

    assert player.player.play_count == 1
    assert player.host_widget.after_calls == []
