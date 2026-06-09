# -*- mode: python ; coding: utf-8 -*-

from PyInstaller.utils.hooks import collect_all
from pathlib import Path


datas = []
binaries = []
hiddenimports = []

for package_name in (
    "av",
    "cv2",
    "ctranslate2",
    "faster_whisper",
    "huggingface_hub",
    "imageio_ffmpeg",
    "PIL",
    "pygame",
    "tokenizers",
    "yt_dlp",
):
    package_datas, package_binaries, package_hiddenimports = collect_all(package_name)
    datas += package_datas
    binaries += package_binaries
    hiddenimports += package_hiddenimports

hiddenimports += ["vlc"]

datas += [("OpenClip.ico", "."), ("background.png", "."), ("background-2.png", ".")]
vlc_runtime = Path("vendor") / "vlc"
if vlc_runtime.exists():
    datas += [(str(vlc_runtime), "vlc")]


a = Analysis(
    ["openclip_app.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="OpenClip",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    icon="OpenClip.ico",
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="OpenClip",
)
