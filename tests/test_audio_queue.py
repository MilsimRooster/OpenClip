from pathlib import Path

from openclip.audio_queue import AudioPreviewQueue


def test_audio_preview_queue_runs_jobs_in_one_worker_and_returns_results(tmp_path: Path):
    thread_ids = []

    def fake_extractor(source_path, clip, cache_dir):
        import threading

        thread_ids.append(threading.get_ident())
        return Path(cache_dir) / f"{clip['rank']}.wav"

    queue = AudioPreviewQueue(extractor=fake_extractor)
    queue.submit("card-1", "video.mp4", {"rank": 1}, tmp_path)
    queue.submit("card-2", "video.mp4", {"rank": 2}, tmp_path)

    results = queue.wait_for_results(2, timeout=2)
    queue.stop()

    assert [result.target for result in results] == ["card-1", "card-2"]
    assert [result.audio_path.name for result in results if result.audio_path] == ["1.wav", "2.wav"]
    assert len(set(thread_ids)) == 1


def test_audio_preview_queue_reports_failures_without_raising(tmp_path: Path):
    def fake_extractor(source_path, clip, cache_dir):
        raise RuntimeError("bad audio")

    queue = AudioPreviewQueue(extractor=fake_extractor)
    queue.submit("card-1", "video.mp4", {"rank": 1}, tmp_path)

    [result] = queue.wait_for_results(1, timeout=2)
    queue.stop()

    assert result.target == "card-1"
    assert result.audio_path is None
    assert result.error == "bad audio"
