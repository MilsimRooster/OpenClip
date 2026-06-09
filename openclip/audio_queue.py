from __future__ import annotations

import queue
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from openclip.audio_preview import ensure_clip_audio_preview


@dataclass(frozen=True)
class AudioPreviewJob:
    target: Any
    source_path: str | Path
    clip: dict[str, Any]
    cache_dir: str | Path


@dataclass(frozen=True)
class AudioPreviewResult:
    target: Any
    audio_path: Path | None
    error: str | None = None


class AudioPreviewQueue:
    def __init__(
        self,
        extractor: Callable[[str | Path, dict[str, Any], str | Path], Path] = ensure_clip_audio_preview,
    ) -> None:
        self.extractor = extractor
        self.jobs: queue.Queue[AudioPreviewJob | None] = queue.Queue()
        self.results: queue.Queue[AudioPreviewResult] = queue.Queue()
        self.worker: threading.Thread | None = None
        self.lock = threading.Lock()

    def submit(self, target: Any, source_path: str | Path, clip: dict[str, Any], cache_dir: str | Path) -> None:
        self.start()
        self.jobs.put(AudioPreviewJob(target=target, source_path=source_path, clip=clip, cache_dir=cache_dir))

    def start(self) -> None:
        with self.lock:
            if self.worker is not None and self.worker.is_alive():
                return
            self.worker = threading.Thread(target=self._run, name="OpenClipAudioPreview", daemon=True)
            self.worker.start()

    def stop(self) -> None:
        if self.worker is None:
            return
        self.jobs.put(None)
        self.worker.join(timeout=2)
        self.worker = None

    def drain_results(self) -> list[AudioPreviewResult]:
        results = []
        while True:
            try:
                results.append(self.results.get_nowait())
            except queue.Empty:
                return results

    def wait_for_results(self, count: int, timeout: float) -> list[AudioPreviewResult]:
        deadline = time.monotonic() + timeout
        results = []
        while len(results) < count and time.monotonic() < deadline:
            try:
                results.append(self.results.get(timeout=0.05))
            except queue.Empty:
                pass
        return results

    def _run(self) -> None:
        while True:
            job = self.jobs.get()
            if job is None:
                return
            try:
                audio_path = self.extractor(job.source_path, job.clip, job.cache_dir)
                self.results.put(AudioPreviewResult(target=job.target, audio_path=audio_path))
            except Exception as exc:
                message = str(exc).strip() or exc.__class__.__name__
                self.results.put(AudioPreviewResult(target=job.target, audio_path=None, error=message))
