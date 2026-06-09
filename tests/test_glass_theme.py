from PIL import Image

from openclip.glass_theme import hex_to_rgb, render_frosted_surface


def test_hex_to_rgb_parses_tk_color_values():
    assert hex_to_rgb("#1a2631") == (26, 38, 49)


def test_render_frosted_surface_keeps_background_variation_visible():
    background = Image.new("RGB", (100, 40))
    for x in range(100):
        for y in range(40):
            background.putpixel((x, y), (x * 2, 80, 180 - x))

    surface = render_frosted_surface(
        background,
        widget_bounds=(10, 5, 40, 20),
        tint="#1a2631",
        opacity=0.18,
        blur_radius=0,
    )

    assert surface.size == (40, 20)
    assert surface.getpixel((0, 0)) != surface.getpixel((39, 0))


def test_render_frosted_surface_diffuses_high_contrast_stripes():
    background = Image.new("RGB", (80, 80))
    for y in range(80):
        color = (245, 245, 245) if y % 8 < 4 else (5, 5, 5)
        for x in range(80):
            background.putpixel((x, y), color)

    surface = render_frosted_surface(
        background,
        widget_bounds=(0, 0, 80, 80),
        tint="#1a2631",
        opacity=0.22,
        blur_radius=18,
    )

    top = surface.getpixel((20, 8))[0]
    bottom = surface.getpixel((20, 12))[0]
    assert abs(top - bottom) < 45
