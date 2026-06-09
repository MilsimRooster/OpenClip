from pathlib import Path


def test_pyinstaller_spec_collects_url_import_dependency():
    spec = Path("OpenClip.spec").read_text(encoding="utf-8")

    assert '"yt_dlp"' in spec
