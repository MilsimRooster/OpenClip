from pathlib import Path


def test_pyinstaller_spec_bundles_second_background():
    spec = Path("OpenClip.spec").read_text(encoding="utf-8")

    assert "background-2.png" in spec
