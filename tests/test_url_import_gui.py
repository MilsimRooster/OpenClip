import ast
from pathlib import Path


def _gui_tree():
    return ast.parse(Path("openclip/gui.py").read_text(encoding="utf-8"))


def _assigns_self_attribute(tree, attribute_name):
    for node in ast.walk(tree):
        targets = []
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, ast.AnnAssign):
            targets = [node.target]
        for target in targets:
            if (
                isinstance(target, ast.Attribute)
                and target.attr == attribute_name
                and isinstance(target.value, ast.Name)
                and target.value.id == "self"
            ):
                return True
    return False


def _contains_constant(tree, value):
    return any(isinstance(node, ast.Constant) and node.value == value for node in ast.walk(tree))


def test_gui_declares_visible_url_import_controls():
    tree = _gui_tree()

    assert _assigns_self_attribute(tree, "url_var")
    assert _assigns_self_attribute(tree, "url_entry")
    assert _assigns_self_attribute(tree, "import_url_button")
    assert _contains_constant(tree, "Import URL")


def test_gui_declares_visible_audio_export_control():
    tree = _gui_tree()

    assert _assigns_self_attribute(tree, "export_audio_button")
    assert _contains_constant(tree, "Export Audio")


def test_gui_declares_visible_reset_control():
    tree = _gui_tree()

    assert _assigns_self_attribute(tree, "reset_button")
    assert _contains_constant(tree, "Reset")


def test_gui_url_import_worker_uses_downloader_module():
    tree = _gui_tree()

    assert _contains_constant(tree, "Importing video from URL...")
    assert any(
        isinstance(node, ast.Name) and node.id == "download_video_from_url"
        for node in ast.walk(tree)
    )
