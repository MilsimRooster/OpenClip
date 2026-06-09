from __future__ import annotations

import wave
from pathlib import Path
from typing import Any

import av


def clip_audio_bounds(clip: dict[str, Any]) -> tuple[float, float]:
    start = max(0.0, float(clip.get("start", 0)))
    end = max(start, float(clip.get("end", start)))
    return start, end


def audio_cache_path(source_path: str | Path, clip: dict[str, Any], cache_dir: str | Path) -> Path:
    source_path = Path(source_path)
    cache_dir = Path(cache_dir)
    rank = int(clip.get("rank", 0))
    start, end = clip_audio_bounds(clip)
    start_ms = round(start * 1000)
    end_ms = round(end * 1000)
    return cache_dir / f"{source_path.stem}_clip_{rank:02d}_{start_ms}_{end_ms}.wav"


def ensure_clip_audio_preview(
    source_path: str | Path,
    clip: dict[str, Any],
    cache_dir: str | Path,
    sample_rate: int = 44100,
) -> Path:
    output_path = audio_cache_path(source_path, clip, cache_dir)
    if output_path.exists() and output_path.stat().st_size > 44:
        return output_path
    output_path.parent.mkdir(parents=True, exist_ok=True)
    extract_clip_audio(source_path, clip, output_path, sample_rate=sample_rate)
    return output_path


def stream_seek_offset(seconds: float, time_base) -> int:
    return round(seconds / float(time_base))


def extract_clip_audio(
    source_path: str | Path,
    clip: dict[str, Any],
    output_path: str | Path,
    sample_rate: int = 44100,
) -> Path:
    source_path = Path(source_path)
    output_path = Path(output_path)
    start, end = clip_audio_bounds(clip)
    resampler = av.AudioResampler(format="s16", layout="stereo", rate=sample_rate)

    with av.open(str(source_path)) as container:
        stream = next((item for item in container.streams if item.type == "audio"), None)
        if stream is None:
            raise RuntimeError(f"No audio stream found in {source_path}")
        container.seek(stream_seek_offset(start, stream.time_base), any_frame=False, backward=True, stream=stream)
        with wave.open(str(output_path), "wb") as wav_file:
            wav_file.setnchannels(2)
            wav_file.setsampwidth(2)
            wav_file.setframerate(sample_rate)
            wrote_frames = False
            for frame in container.decode(stream):
                frame_time = float(frame.time or 0)
                if frame_time > end:
                    break
                if frame_time + float(frame.samples / frame.sample_rate) < start:
                    continue
                frames = resampler.resample(frame)
                if not isinstance(frames, list):
                    frames = [frames]
                for resampled in frames:
                    wav_file.writeframes(resampled.to_ndarray().T.tobytes())
                    wrote_frames = True
    if not wrote_frames:
        output_path.unlink(missing_ok=True)
        raise RuntimeError("Unable to extract audio preview for selected clip.")
    return output_path
