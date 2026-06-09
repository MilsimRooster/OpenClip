from __future__ import annotations

from pathlib import Path
from typing import Any

from openclip.preview import clip_duration, slider_to_seconds
from openclip.vlc_runtime import load_vlc_runtime


def vlc_instance_args() -> tuple[str, ...]:
    return (
        "--quiet",
        "--no-video-title-show",
        "--avcodec-hw=any",
        "--file-caching=600",
    )


def local_to_source_milliseconds(clip: dict[str, Any], local_seconds: float) -> int:
    return round(slider_to_seconds(clip, local_seconds) * 1000)


def source_milliseconds_to_local_seconds(clip: dict[str, Any], source_milliseconds: int) -> float:
    start = float(clip.get("start", 0))
    duration = clip_duration(clip)
    local = (max(0, int(source_milliseconds)) / 1000) - start
    return max(0.0, min(duration, local))


class EmbeddedVlcClipPlayer:
    def __init__(self, host_widget: Any, video_path: str | Path, clip: dict[str, Any]) -> None:
        runtime = load_vlc_runtime()
        if runtime is None:
            raise RuntimeError("VLC runtime is unavailable.")

        self.host_widget = host_widget
        self.video_path = Path(video_path)
        self.clip = clip
        self.vlc = runtime.module
        self.instance = self.vlc.Instance(*vlc_instance_args())
        if self.instance is None:
            raise RuntimeError("Unable to create VLC preview instance.")
        self.player = self.instance.media_player_new()
        self.media = self.instance.media_new(str(self.video_path))
        self.media.add_option(":no-video-title-show")
        self.player.set_media(self.media)
        self.attached = False
        self.started = False

    def attach(self) -> None:
        if self.attached:
            return
        self.host_widget.update_idletasks()
        handle = int(self.host_widget.winfo_id())
        if hasattr(self.player, "set_hwnd"):
            self.player.set_hwnd(handle)
        else:
            self.player.set_xwindow(handle)
        self.attached = True

    def play_from(self, local_seconds: float) -> None:
        self.attach()
        self.player.play()
        self.started = True
        if local_seconds > 0.05:
            self.host_widget.after(160, lambda: self.seek(local_seconds))

    def pause(self) -> None:
        if self.started:
            self.player.pause()

    def stop(self) -> None:
        if self.started:
            self.player.stop()
        self.started = False

    def seek(self, local_seconds: float) -> None:
        self.player.set_time(local_to_source_milliseconds(self.clip, local_seconds))

    def local_seconds(self) -> float | None:
        milliseconds = self.player.get_time()
        if milliseconds is None or milliseconds < 0:
            return None
        return source_milliseconds_to_local_seconds(self.clip, milliseconds)

    def close(self) -> None:
        self.stop()
        self.player.release()
        self.media.release()
        self.instance.release()
