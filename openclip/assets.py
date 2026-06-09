from __future__ import annotations

import sys
from pathlib import Path


def app_asset_path(filename: str) -> Path | None:
    candidates = []
    bundle_dir = getattr(sys, "_MEIPASS", None)
    if bundle_dir:
        candidates.append(Path(bundle_dir) / filename)
    candidates.extend(
        [
            Path.cwd() / filename,
            Path(__file__).resolve().parent.parent / filename,
        ]
    )
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None
