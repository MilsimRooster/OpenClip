# OpenClip Upgrade Report

Report date: 2026-06-09

## Preservation

- Stable rollback copy remains at `C:\Users\KDLEA\OneDrive\Documents\OpenClip-stable`.
- Development copy is `C:\Users\KDLEA\OneDrive\Documents\OpenClip-next`.
- Development branch is `upgrade/opus-style-workflow`.
- The original `OpenClip` folder was left in place for the currently running app/testing flow.

## Features Preserved

- MP4 file selection.
- Faster Whisper video transcription.
- Transcript-driven clip candidate generation.
- Candidate preview cards with scrub/play and audio preview.
- Save analysis JSON and Resolve handoff script.
- Open selected candidates in DaVinci Resolve.
- Packaged `OpenClip.exe` GUI mode.
- Packaged Resolve runner mode using `--openclip-run-resolve-script`.

## Features Improved

- Added explicit MP4 upload validation before a file is accepted in the GUI.
- Added selected-file details showing filename, size, and full path.
- Added a visible workflow status line: `Upload > Analyze > Review > Export`.
- Updated status wording during analysis to better describe the work being done.
- Added richer clip intelligence metadata for each generated candidate.
- Added transcript-based detection-source and content-type classifications.
- Added clip intelligence fields to Moment Details and Resolve marker notes.
- Added review controls for renaming clips, adjusting start/end, favoriting, rejecting/restoring, and select/deselect export.
- Added review sorting by confidence, duration, timeline position, and favorites.
- Changed export payload generation to honor explicit review decisions.
- Added mouse-wheel scrolling across the clip review canvas and preview-card controls.
- Added visual fallback candidate generation for empty-transcript videos.
- Added bounded review trim validation so invalid ranges are caught inside OpenClip before Resolve handoff.
- Updated the build script so `OpenClip-shareable.zip` is refreshed from the current packaged output.
- Added editor-neutral clip-pack export for selected reviewed clips, including standalone MP4s and metadata files.
- Lightened the glass/card palette and background treatment to reduce opaque black surfaces while preserving readability.
- Added background-sampled faux glass rendering for controls, side panels, review panel, busy strip, preview grid, and clip cards.
- Reduced glass banding by increasing background diffusion and matching form/row fields to the glass surface instead of the old dark panel color.
- Documented the current architecture, safe edit areas, and known limitations in `BASELINE.md`.

## Files Modified In OpenClip-next

- `openclip/gui.py`
- `openclip/mousewheel.py`
- `openclip/models.py`
- `openclip/review.py`
- `openclip/scoring.py`
- `openclip/visual_fallback.py`
- `openclip/preview.py`
- `openclip/clip_export.py`
- `openclip/glass_theme.py`
- `openclip/resolve_handoff.py`
- `Build-OpenClip.ps1`
- `OpenClip.spec`
- `tests/test_visual_theme.py`
- `tests/test_glass_theme.py`
- `tests/test_analyzer.py`
- `tests/test_gui_helpers.py`
- `tests/test_mousewheel.py`
- `tests/test_review.py`
- `tests/test_resolve_handoff.py`
- `tests/test_scoring.py`
- `tests/test_visual_fallback.py`
- `BASELINE.md`
- `CHANGELOG.md`
- `UPGRADE_REPORT.md`

## Verification

- `python -m pytest`: 78 passed.
- FFmpeg discovery: bundled `imageio-ffmpeg` binary found.
- Clip-pack render smoke: generated a 2-second MP4, exported a selected subclip, and verified MP4 plus `clips.json`, `clips.csv`, and `clips_summary.txt`.
- Rebuilt packaged app with `.\Build-OpenClip.ps1`.
- Packaged runner smoke:
  - success runner exited `0`
  - forced failure runner exited `1`
  - failure surfaced through stderr without timing out
- Packaged clip-pack smoke: `OpenClip.exe --openclip-run-resolve-script` imported `openclip.clip_export`, found bundled FFmpeg inside `_internal\imageio_ffmpeg`, and rendered a selected MP4 clip plus metadata.
- Refreshed `OpenClip-shareable.zip` from `dist\OpenClip`; verified it contains `OpenClip\OpenClip.exe` and bundled FFmpeg.

## Build Instructions

From `C:\Users\KDLEA\OneDrive\Documents\OpenClip-next`:

```powershell
.\Build-OpenClip.ps1
```

Built app:

```text
C:\Users\KDLEA\OneDrive\Documents\OpenClip-next\dist\OpenClip\OpenClip.exe
```

## Run Instructions

Development:

```powershell
python -m openclip.gui
```

Packaged draft:

```powershell
.\dist\OpenClip\OpenClip.exe
```

## Export Instructions

1. Choose an MP4.
2. Press Start.
3. Review candidate clips.
4. Leave `Send to Resolve` checked for clips to export.
5. Press `Open in Resolve` to launch Resolve and create the candidate timeline.
6. Press `Save` when JSON and Resolve handoff files are needed.

## Rollback Instructions

Use `C:\Users\KDLEA\OneDrive\Documents\OpenClip-stable` as the known-good rollback copy.

If `OpenClip-next` becomes unstable:

1. Close any running `OpenClip-next\dist\OpenClip\OpenClip.exe` process.
2. Delete or archive `C:\Users\KDLEA\OneDrive\Documents\OpenClip-next`.
3. Copy `OpenClip-stable` back to a fresh `OpenClip-next`.
4. Recreate the development branch in the fresh copy.

## Known Limitations

- Drag-and-drop upload is not implemented yet.
- Analysis progress still does not expose all detailed internal stages.
- Clip intelligence uses transcript heuristics first and visual fallback when transcript generation produces no candidates.
- Review workflow supports rename, trim, favorite, reject, select/deselect, re-run, and sort.
- Standalone MP4 clip rendering and structured export folders are not implemented yet.

## Remaining Improvement Opportunities

- Add a real drag-and-drop upload target.
- Add stage-level analysis progress callbacks.
- Add dedicated scene, motion, and audio analysis to support non-transcript detection signals.
- Add standalone metadata export and rendered clip export controls.
- Add standalone MP4 clip rendering plus `clips.json`, `clips.csv`, and `clips_summary.txt`.
- Improve visual polish after workflow/export behavior is stable.

## Recommended Next Action

Build the DaVinci/export structure phase next: add standalone metadata exports such as `clips.json`, `clips.csv`, and `clips_summary.txt`, then consider rendered MP4 clip export once the metadata folder flow is stable.
