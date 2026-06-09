# OpenClip Last Known Good

Locked on 2026-06-09 after manual visual approval.

This baseline includes:
- URL import workflow.
- Local MP4 upload workflow.
- Clip review, trim, favorite, reject, and export selection.
- Export Clips folder output.
- DaVinci Resolve handoff.
- Stable non-VLC preview path.
- `background-2.png` black/white art direction.
- Black, white, and red visual theme with white cards, black card text, and red action buttons.

Verification before lock:
- `python -m py_compile openclip\gui.py`
- `python -m pytest` passed with 109 tests.
- `Build-OpenClip.ps1` completed successfully.
- Packaged app launched from `dist\OpenClip\OpenClip.exe`.
- `OpenClip-shareable.zip` rebuilt successfully.
