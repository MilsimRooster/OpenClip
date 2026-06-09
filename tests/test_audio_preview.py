from pathlib import Path

from fractions import Fraction

from openclip.audio_preview import audio_cache_path, clip_audio_bounds, stream_seek_offset


def test_audio_cache_path_is_stable_and_filesystem_safe(tmp_path: Path):
    source = Path(r"F:\Videos\GH010370.MP4")
    clip = {"rank": 2, "start": 12.345, "end": 67.891}

    path = audio_cache_path(source, clip, tmp_path)

    assert path.parent == tmp_path
    assert path.name == "GH010370_clip_02_12345_67891.wav"


def test_clip_audio_bounds_clamps_negative_values():
    clip = {"start": -5, "end": 10}

    assert clip_audio_bounds(clip) == (0.0, 10.0)


def test_stream_seek_offset_uses_stream_time_base():
    assert stream_seek_offset(23.0, Fraction(1, 48000)) == 1104000
