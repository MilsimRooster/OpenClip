from __future__ import annotations

from PIL import Image, ImageEnhance, ImageFilter


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    normalized = value.strip().lstrip("#")
    if len(normalized) != 6:
        raise ValueError(f"Expected a 6-digit hex color, got {value!r}.")
    return tuple(int(normalized[index : index + 2], 16) for index in (0, 2, 4))


def render_frosted_surface(
    background: Image.Image,
    widget_bounds: tuple[int, int, int, int],
    tint: str,
    opacity: float,
    blur_radius: float = 7,
    brightness: float = 1.12,
    contrast: float = 0.92,
) -> Image.Image:
    x, y, width, height = widget_bounds
    width = max(1, int(width))
    height = max(1, int(height))
    x = max(0, min(int(x), max(0, background.width - 1)))
    y = max(0, min(int(y), max(0, background.height - 1)))
    right = min(background.width, x + width)
    bottom = min(background.height, y + height)

    crop = background.crop((x, y, right, bottom)).convert("RGB")
    if crop.size != (width, height):
        padded = Image.new("RGB", (width, height), crop.getpixel((0, 0)))
        padded.paste(crop, (0, 0))
        crop = padded

    if blur_radius > 0:
        crop = crop.filter(ImageFilter.GaussianBlur(radius=blur_radius))
    crop = ImageEnhance.Brightness(crop).enhance(brightness)
    crop = ImageEnhance.Contrast(crop).enhance(contrast)
    tint_layer = Image.new("RGB", crop.size, hex_to_rgb(tint))
    return Image.blend(crop, tint_layer, max(0.0, min(1.0, float(opacity))))
