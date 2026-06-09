from __future__ import annotations

MOUSE_WHEEL_EVENTS = ("<MouseWheel>", "<Button-4>", "<Button-5>")


def mousewheel_scroll_units(event) -> int:
    delta = int(getattr(event, "delta", 0) or 0)
    if delta:
        if abs(delta) < 120:
            return -1 if delta > 0 else 1
        units = int(-delta / 120)
        return units if units else (-1 if delta > 0 else 1)

    button_number = getattr(event, "num", None)
    if button_number == 4:
        return -1
    if button_number == 5:
        return 1
    return 0


def bind_mousewheel_tree(widget, handler) -> None:
    for event_name in MOUSE_WHEEL_EVENTS:
        widget.bind(event_name, handler, add="+")
    for child in widget.winfo_children():
        bind_mousewheel_tree(child, handler)
