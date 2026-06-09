# OpenClip

OpenClip is a local-first Windows tool for finding short, useful moments inside MP4 files or public video URLs. It gives you a GUI to import, analyze, review, trim, reject, export clips, export audio, or hand selected moments to DaVinci Resolve.

![OpenClip importing a URL](docs/screenshots/openclip-importing-url.png)

![OpenClip reviewing candidate clips](docs/screenshots/openclip-review-clips.png)

## Download

Download the Windows build from the v1.0 release:

[OpenClip v1.0.0 for Windows](https://github.com/MilsimRooster/OpenClip/releases/tag/v1.0.0)

On the release page, download:

```text
OpenClip-v1.0-Windows.zip
```

Do not download GitHub's automatic `Source code (zip)` file unless you are a developer. The source-code zip does not include `OpenClip.exe`.

After downloading, unzip `OpenClip-v1.0-Windows.zip`, open the `OpenClip-v1.0-Windows` folder, then double-click `OpenClip.exe`.

## What It Does

- Upload a local MP4 or paste a public/permitted video URL.
- Analyze the video for short candidate moments.
- Review clips with preview video, scrub control, and audio.
- Rename, trim, favorite, reject, or deselect clips before export.
- Export selected clips as standalone MP4 files for any editor.
- Export selected clip audio as standalone WAV files.
- Send selected clips directly into DaVinci Resolve when Resolve scripting is available.
- Reset the app and start a new source without relaunching.

## Quick Start

1. Open `OpenClip.exe`.
2. Click `Upload File` for a local MP4, or paste a URL and click `Import URL`.
3. Click `Start`.
4. Review the candidate clips.
5. Use `Export Clips`, `Export Audio`, or `Open in Resolve`.

The first analysis on a new machine can take longer while the speech model downloads or prepares. URL import requires internet access.

## DaVinci Resolve

`Open in Resolve` is optional. It launches DaVinci Resolve and sends only the clips still selected for export. Resolve handoff requires DaVinci Resolve Studio/Desktop scripting to be available on the machine.

OpenClip also writes standard MP4 and WAV outputs, so Premiere Pro, Final Cut, CapCut, Audacity, Audition, and other editors can use the exported files without needing Resolve.

## Build From Source

Create a virtual environment, install requirements, then run the GUI:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m openclip.gui
```

Build the Windows app folder:

```powershell
.\Build-OpenClip.ps1
```

The build appears under:

```text
dist\OpenClip
```

## CLI

Analyze a local MP4:

```powershell
python -m openclip analyze-mp4 "E:\Videos\long-video.mp4" -o .\outputs\long-video.analysis.json --model base --device cpu --compute-type int8 --top 10
```

Create a DaVinci Resolve handoff script:

```powershell
python -m openclip resolve-handoff .\outputs\long-video.analysis.json -o .\outputs\openclip_resolve_handoff.py --frame-rate 30
```

## Notes

- Windows SmartScreen may warn on first launch because this is an unsigned local build.
- The packaged release bundles the app runtime and FFmpeg support.
- The source repo does not include generated downloads, analysis outputs, build folders, or the packaged release binary.
