from __future__ import annotations

from pathlib import Path

from openclip.assets import app_asset_path

APP_TITLE = "OpenClip"
APP_SUBTITLE = "Drop in an MP4 or paste in a URL."
TITLE_FONT_CANDIDATES = ("Zero Hour", "Orbitron", "Bahnschrift SemiBold", "Segoe UI")
ICON_FILENAME = "OpenClip.ico"


def preferred_title_font(available_fonts) -> str:
    available = {str(name).lower(): str(name) for name in available_fonts}
    for candidate in TITLE_FONT_CANDIDATES:
        match = available.get(candidate.lower())
        if match:
            return match
    return "Segoe UI"


def app_icon_path() -> Path | None:
    return app_asset_path(ICON_FILENAME)
