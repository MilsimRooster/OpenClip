from openclip.assets import app_asset_path
from openclip.gui import BACKGROUND_ASSET_CANDIDATES


def test_app_asset_path_finds_background_image():
    path = app_asset_path("background.png")

    assert path is not None
    assert path.name == "background.png"


def test_background_two_is_preferred_when_available():
    assert BACKGROUND_ASSET_CANDIDATES[0] == "background-2.png"
    path = app_asset_path(BACKGROUND_ASSET_CANDIDATES[0])

    assert path is not None
    assert path.name == "background-2.png"
