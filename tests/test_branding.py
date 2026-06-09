from openclip.branding import APP_SUBTITLE, app_icon_path, preferred_title_font


def test_subtitle_does_not_call_the_mp4_long():
    assert APP_SUBTITLE == "Drop in an MP4 or paste in a URL."


def test_preferred_title_font_uses_zero_hour_when_available():
    assert preferred_title_font(["Segoe UI", "Zero Hour"]) == "Zero Hour"
    assert preferred_title_font(["Segoe UI"]) == "Segoe UI"


def test_app_icon_path_finds_project_icon():
    icon_path = app_icon_path()

    assert icon_path is not None
    assert icon_path.name == "OpenClip.ico"
