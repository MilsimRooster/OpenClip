import os
from pathlib import Path

from openclip.vlc_runtime import configure_vlc_environment, find_vlc_runtime_dir


def test_find_vlc_runtime_dir_prefers_env_path(tmp_path, monkeypatch):
    vlc_dir = tmp_path / "portable-vlc"
    plugins_dir = vlc_dir / "plugins"
    plugins_dir.mkdir(parents=True)
    (vlc_dir / "libvlc.dll").write_bytes(b"fake")
    monkeypatch.setenv("OPENCLIP_VLC_DIR", str(vlc_dir))

    assert find_vlc_runtime_dir([]) == vlc_dir


def test_configure_vlc_environment_sets_dll_and_plugin_paths(tmp_path, monkeypatch):
    vlc_dir = tmp_path / "vlc"
    plugins_dir = vlc_dir / "plugins"
    plugins_dir.mkdir(parents=True)
    (vlc_dir / "libvlc.dll").write_bytes(b"fake")
    added_paths: list[str] = []

    configure_vlc_environment(vlc_dir, add_dll_directory=added_paths.append)

    assert added_paths == [str(vlc_dir)]
    assert str(vlc_dir) in os.environ["PATH"].split(os.pathsep)
    assert os.environ["VLC_PLUGIN_PATH"] == str(plugins_dir)
    assert os.environ["PYTHON_VLC_LIB_PATH"] == str(vlc_dir / "libvlc.dll")
    assert os.environ["PYTHON_VLC_MODULE_PATH"] == str(plugins_dir)


def test_find_vlc_runtime_dir_ignores_incomplete_folders(tmp_path, monkeypatch):
    incomplete = tmp_path / "vlc"
    incomplete.mkdir()
    monkeypatch.delenv("OPENCLIP_VLC_DIR", raising=False)

    assert find_vlc_runtime_dir([incomplete]) is None
