import ast
from pathlib import Path


def _clip_preview_card_init_calls():
    source = Path("openclip/gui.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == "ClipPreviewCard":
            for child in node.body:
                if isinstance(child, ast.FunctionDef) and child.name == "__init__":
                    return list(ast.walk(child))
    raise AssertionError("ClipPreviewCard.__init__ was not found")


def _pack_call_for_variable(nodes, variable_name):
    for node in nodes:
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if not isinstance(func, ast.Attribute) or func.attr != "pack":
            continue
        owner = func.value
        if isinstance(owner, ast.Name) and owner.id == variable_name:
            return node
    raise AssertionError(f"{variable_name}.pack(...) was not found")


def _keyword_value(call, name):
    for keyword in call.keywords:
        if keyword.arg == name:
            return keyword.value
    return None


def _assigns_self_attribute(nodes, attribute_name):
    for node in nodes:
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


def test_clip_card_control_rows_do_not_create_full_width_opaque_bands():
    nodes = _clip_preview_card_init_calls()

    for variable_name in ("edit_row", "trim_row", "review_row", "row"):
        pack_call = _pack_call_for_variable(nodes, variable_name)
        assert _keyword_value(pack_call, "fill") is None

        anchor = _keyword_value(pack_call, "anchor")
        assert isinstance(anchor, ast.Constant)
        assert anchor.value == "w"


def test_clip_card_declares_optional_vlc_player_and_fallback_canvas():
    nodes = _clip_preview_card_init_calls()

    assert _assigns_self_attribute(nodes, "vlc_player")
    assert _assigns_self_attribute(nodes, "canvas")
