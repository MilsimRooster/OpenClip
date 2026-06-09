from types import SimpleNamespace

from openclip.mousewheel import MOUSE_WHEEL_EVENTS, bind_mousewheel_tree, mousewheel_scroll_units


class FakeWidget:
    def __init__(self, children=None):
        self.children = children or []
        self.bindings = []

    def bind(self, event_name, handler, add=None):
        self.bindings.append((event_name, handler, add))

    def winfo_children(self):
        return self.children


def test_mousewheel_scroll_units_supports_windows_wheel_direction():
    assert mousewheel_scroll_units(SimpleNamespace(delta=120)) == -1
    assert mousewheel_scroll_units(SimpleNamespace(delta=-120)) == 1


def test_mousewheel_scroll_units_supports_linux_button_events():
    assert mousewheel_scroll_units(SimpleNamespace(delta=0, num=4)) == -1
    assert mousewheel_scroll_units(SimpleNamespace(delta=0, num=5)) == 1


def test_bind_mousewheel_tree_binds_widget_and_descendants():
    grandchild = FakeWidget()
    child = FakeWidget([grandchild])
    root = FakeWidget([child])

    def handler(_event):
        return "break"

    bind_mousewheel_tree(root, handler)

    for widget in (root, child, grandchild):
        assert [event_name for event_name, _handler, add in widget.bindings] == list(MOUSE_WHEEL_EVENTS)
        assert all(add == "+" for _event_name, _handler, add in widget.bindings)
