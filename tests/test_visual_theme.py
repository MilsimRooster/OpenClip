from openclip.gui import COLORS


def _average_channel(hex_color: str) -> float:
    value = hex_color.lstrip("#")
    channels = [int(value[index : index + 2], 16) for index in (0, 2, 4)]
    return sum(channels) / len(channels)


def test_card_surfaces_are_light_for_black_white_red_theme():
    assert _average_channel(COLORS["glass"]) >= 230
    assert _average_channel(COLORS["panel"]) >= 230
    assert _average_channel(COLORS["panel_alt"]) >= 245
    assert _average_channel(COLORS["glass_soft"]) >= 210
    assert _average_channel(COLORS["glass_lift"]) >= 200


def test_form_fields_are_light_and_blend_with_cards():
    assert _average_channel(COLORS["field"]) >= 245
    assert abs(_average_channel(COLORS["field"]) - _average_channel(COLORS["glass"])) <= 16


def test_light_card_text_is_dark():
    assert _average_channel(COLORS["text"]) <= 16
    assert _average_channel(COLORS["muted"]) <= 48


def test_red_accent_theme_is_active():
    button = COLORS["cyan"].lstrip("#")
    red = int(button[0:2], 16)
    green = int(button[2:4], 16)
    blue = int(button[4:6], 16)

    assert red > green
    assert red > blue
    assert COLORS["button_text"] == "#ffffff"
