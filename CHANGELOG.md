# Changelog

## 2026-06-09

- Created full rollback copy at `C:\Users\KDLEA\OneDrive\Documents\OpenClip-stable`.
- Created development copy at `C:\Users\KDLEA\OneDrive\Documents\OpenClip-next`.
- Created development branch `upgrade/opus-style-workflow` in `OpenClip-next`.
- Documented the current architecture, workflow, build commands, known limitations, and safe modification areas in `BASELINE.md`.
- Verified the development copy with `python -m pytest -q` and packaged runner smoke tests.
- Added upload validation helpers for MP4-only selection.
- Added selected-file details that show filename, size, and full path.
- Added a visible workflow status line for `Upload > Analyze > Review > Export`.
- Added Phase 3 clip intelligence metadata: `clip_id`, `confidence`, `detection_source`, `content_type`, and `selection_reason`.
- Added transcript-based detection-source classification for speech activity, pause before action, audio peak, motion spike, scene change, and visual distinction signals.
- Added content-type classification for hooks, highlights, reactions, transitions, and endings.
- Added Phase 3 metadata to Moment Details and DaVinci Resolve marker notes.
- Added Phase 4 review helpers and GUI controls for rename, start/end trim, favorite, reject/restore, select/deselect, and re-run.
- Added review sorting by confidence, duration, timeline position, and favorites.
- Changed reviewed export behavior so rejected or deselected clips are excluded instead of silently exporting everything.
- Added mouse-wheel scrolling across the clip review canvas and preview-card controls for easier long-video review.
- Added visual fallback candidate generation when Whisper returns no usable transcript segments, preventing empty results on action-heavy/no-speech videos.
- Added review trim validation so negative starts and ends beyond the source video length are caught before Resolve export.
- Updated the build script to refresh `OpenClip-shareable.zip` from the packaged draft.
- Added editor-neutral `Export Clips` workflow that renders selected clips into an organized MP4 folder with JSON, CSV, and summary metadata.
- Lightened the glass and card theme tokens so panels read less like opaque black boxes and more like smoky translucent surfaces.
- Added background-sampled faux glass surfaces so major panels and clip cards inherit the manga background texture instead of rendering as flat solid fills.
- Smoothed the faux-glass render and replaced hard dark card field backgrounds to reduce horizontal banding/blinds artifacts.
