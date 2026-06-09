from pathlib import Path

import pytest

from openclip.url_import import (
    build_ytdlp_options,
    download_video_from_url,
    is_supported_video_url,
)


def test_is_supported_video_url_accepts_http_and_https_only():
    assert is_supported_video_url("https://www.youtube.com/watch?v=abc123")
    assert is_supported_video_url("http://example.com/video.mp4")
    assert not is_supported_video_url("file:///C:/video.mp4")
    assert not is_supported_video_url("not a url")


def test_build_ytdlp_options_keeps_downloads_organized(tmp_path: Path):
    options = build_ytdlp_options(tmp_path, ffmpeg_location=Path("C:/ffmpeg/bin/ffmpeg.exe"))

    assert options["paths"]["home"] == str(tmp_path)
    assert "%(title).180B [%(id)s]" in options["outtmpl"]["default"]
    assert options["merge_output_format"] == "mp4"
    assert options["noplaylist"] is True
    assert options["noprogress"] is True
    assert Path(options["ffmpeg_location"]) == Path("C:/ffmpeg/bin/ffmpeg.exe")


def test_build_ytdlp_options_preserves_bundled_imageio_ffmpeg_exe(tmp_path: Path):
    bundled = tmp_path / "imageio_ffmpeg" / "binaries" / "ffmpeg-win-x86_64-v7.1.exe"
    bundled.parent.mkdir(parents=True)
    bundled.write_bytes(b"fake")

    options = build_ytdlp_options(tmp_path, ffmpeg_location=bundled)

    assert Path(options["ffmpeg_location"]) == bundled


def test_download_video_from_url_returns_downloaded_mp4(tmp_path: Path):
    class FakeDownloader:
        def __init__(self, options):
            self.options = options

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def extract_info(self, url, download):
            assert download is True
            output = Path(self.options["paths"]["home"]) / "Test Video [abc123]" / "Test Video [abc123].mp4"
            output.parent.mkdir(parents=True)
            output.write_bytes(b"fake mp4")
            return {
                "id": "abc123",
                "title": "Test Video",
                "webpage_url": url,
                "requested_downloads": [{"filepath": str(output)}],
            }

    result = download_video_from_url(
        "https://example.com/watch?v=abc123",
        tmp_path,
        downloader_factory=FakeDownloader,
        ffmpeg_location=None,
    )

    assert result.path == tmp_path / "Test Video [abc123]" / "Test Video [abc123].mp4"
    assert result.title == "Test Video"
    assert result.source_url == "https://example.com/watch?v=abc123"


def test_download_video_from_url_rejects_bad_url(tmp_path: Path):
    with pytest.raises(ValueError, match="public video URL"):
        download_video_from_url("not a url", tmp_path)
