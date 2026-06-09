from pathlib import Path

from openclip.video_preview_queue import VideoPreviewQueue


def test_video_preview_queue_runs_jobs_in_one_worker_and_returns_results(tmp_path: Path):
    thread_ids = []

    def fake_renderer(source_path, clip, cache_dir):
        import threading

        thread_ids.append(threading.get_ident())
        return Path(cache_dir) / f"{clip['rank']}.mp4"

    queue = VideoPreviewQueue(renderer=fake_renderer)
    queue.submit("card-1", "video.mp4", {"rank": 1}, tmp_path)
    queue.submit("card-2", "video.mp4", {"rank": 2}, tmp_path)

    results = queue.wait_for_results(2, timeout=2)
    queue.stop()

    assert [result.target for result in results] == ["card-1", "card-2"]
    assert [result.video_path.name for result in results if result.video_path] == ["1.mp4", "2.mp4"]
    assert len(set(thread_ids)) == 1


def test_video_preview_queue_reports_failures_without_raising(tmp_path: Path):
    def fake_renderer(source_path, clip, cache_dir):
        raise RuntimeError("bad video")

    queue = VideoPreviewQueue(renderer=fake_renderer)
    queue.submit("card-1", "video.mp4", {"rank": 1}, tmp_path)

    [result] = queue.wait_for_results(1, timeout=2)
    queue.stop()

    assert result.target == "card-1"
    assert result.video_path is None
    assert result.error == "bad video"
