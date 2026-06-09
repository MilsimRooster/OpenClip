# OpenClip Baseline

Baseline date: 2026-06-09

## Environment Layout

- Stable copy: `C:\Users\KDLEA\OneDrive\Documents\OpenClip-stable`
- Development copy: `C:\Users\KDLEA\OneDrive\Documents\OpenClip-next`
- Development branch: `upgrade/opus-style-workflow`
- Original working folder left in place: `C:\Users\KDLEA\OneDrive\Documents\OpenClip`

`OpenClip-stable` is the rollback copy and should be treated as read-only. All upgrade work should happen in `OpenClip-next`.

## Existing Functionality

- User can choose an MP4 through the GUI upload button.
- User can analyze an MP4 with Faster Whisper transcription.
- Analysis produces ranked candidate clips from transcript windows.
- GUI shows candidate clip review cards with video preview, scrubbing, audio preview, score, details, and Resolve selection checkbox.
- User can save analysis JSON plus a DaVinci Resolve handoff script.
- User can launch DaVinci Resolve and hand off selected candidates from the GUI.
- Packaged app can run as the GUI or as a Resolve script runner using `--openclip-run-resolve-script`.

## Current Architecture

- `openclip_app.py`: PyInstaller entrypoint.
- `openclip/app_entry.py`: dispatches GUI mode vs packaged Resolve runner mode.
- `openclip/gui.py`: Tkinter desktop UI, review cards, busy/loading states, save/export controls.
- `openclip/analyzer.py`: orchestrates video transcription and transcript analysis.
- `openclip/transcription.py`: Faster Whisper integration, CUDA/DLL path setup, Hugging Face warning suppression.
- `openclip/scoring.py`: heuristic transcript-window candidate building and ranking.
- `openclip/models.py`: transcript, candidate, scored clip, and analysis data models.
- `openclip/preview.py`: video frame preview helpers.
- `openclip/audio_preview.py`: audio extraction for preview playback.
- `openclip/audio_queue.py`: single-worker preview-audio queue.
- `openclip/selection.py`: selected-candidate filtering for export.
- `openclip/resolve_handoff.py`: generated DaVinci Resolve script writer.
- `openclip/resolve_launcher.py`: Resolve process launch, packaged runner command, readiness retry logic.
- `openclip/cli.py`: command-line transcript/video analysis and Resolve script generation.
- `OpenClip.spec`: PyInstaller packaging recipe.
- `Build-OpenClip.ps1`: shareable Windows build script.

## Build Commands

Run tests:

```powershell
python -m pytest -q
```

Build packaged folder:

```powershell
.\Build-OpenClip.ps1
```

Packaged output:

```text
dist\OpenClip\OpenClip.exe
```

## Run Commands

Development GUI:

```powershell
python -m openclip.gui
```

Launcher script:

```powershell
.\Start-OpenClip-GUI.ps1
```

Packaged app:

```powershell
.\dist\OpenClip\OpenClip.exe
```

CLI analysis:

```powershell
python -m openclip analyze-mp4 "E:\Videos\source.mp4" -o .\outputs\source.analysis.json --model base --device cpu --compute-type int8 --top 10
```

Resolve handoff script:

```powershell
python -m openclip resolve-handoff .\outputs\source.analysis.json -o .\outputs\source.resolve_handoff.py --frame-rate 30
```

## Verified Baseline

- `OpenClip-next`: `python -m pytest -q` passed with 60 tests.
- Packaged runner smoke in `OpenClip-next` passed:
  - success script exited `0`
  - forced failure script exited `1`
  - failure message was captured without a PyInstaller crash popup
- `OpenClip-stable` and `OpenClip-next` were copied from the current working folder with Robocopy, including build outputs and shareable ZIP.

## Current Workflow

1. Upload/choose MP4.
2. Pick Whisper model, acceleration, and max clip length.
3. Start analysis.
4. Review generated candidates in the clip grid.
5. Scrub/play preview cards and read moment details.
6. Check clips to send to Resolve.
7. Save JSON/handoff files or open selected clips in Resolve.

## Known Limitations

- Clip detection is primarily transcript-driven and heuristic.
- Detection source and content type are classified from transcript-level signals first. If no usable transcript is found, visual motion/frame-change fallback now creates reviewable candidates.
- Review cards now allow selection, renaming, trimming start/end, favoriting, rejecting/restoring, re-running, sorting, and mouse-wheel scrolling through long result sets.
- Export is Resolve-handoff oriented; it does not yet render standalone MP4 clips to a structured export folder.
- Progress states are basic and do not yet expose detailed stages like reading video, detecting scenes, or building candidates.
- Drag-and-drop upload is not yet implemented; upload currently uses a file picker.
- GUI visual polish is improved but still Tkinter-limited.

## Areas Safe To Modify

- UI layout and workflow state in `openclip/gui.py`.
- Review card controls in `openclip/gui.py`.
- Candidate metadata in `openclip/models.py`, `openclip/scoring.py`, and `openclip/analyzer.py`.
- Export structure additions beside the existing Resolve handoff.
- Documentation and tests.

## Areas To Treat Carefully

- `openclip/resolve_handoff.py`: existing Resolve timeline/subclip behavior is working and should be preserved by tests.
- `openclip/resolve_launcher.py`: packaged runner and Resolve readiness behavior recently fixed.
- `openclip/audio_queue.py` and `openclip/audio_preview.py`: audio preview stability depends on the single-worker queue.
- `OpenClip.spec` and `Build-OpenClip.ps1`: packaging works and should only be changed deliberately.
- `OpenClip-stable`: rollback copy, do not edit.
