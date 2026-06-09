from pathlib import Path

from openclip.gui import (
    build_save_paths,
    copy_analysis_if_needed,
    experimental_vlc_preview_enabled,
    format_file_details,
    format_clip_summary,
    format_error_message,
    format_workflow_status,
    initial_ui_state_values,
    is_supported_video_path,
    parse_duration_label,
    resolve_analysis_runtime_settings,
    resolve_acceleration_settings,
)


def test_build_save_paths_uses_selected_video_name(tmp_path: Path):
    video = tmp_path / "Long Talk.mp4"

    paths = build_save_paths(video, tmp_path / "saved.analysis.json")

    assert paths.analysis_path == tmp_path / "saved.analysis.json"
    assert paths.resolve_script_path == tmp_path / "saved.resolve_handoff.py"


def test_format_clip_summary_includes_rank_score_and_title():
    clip = {
        "rank": 2,
        "score": 84,
        "title": "Do This First",
        "start": 10.5,
        "end": 43.0,
        "reason": "Actionable language.",
    }

    summary = format_clip_summary(clip)

    assert "#2" in summary
    assert "84" in summary
    assert "Do This First" in summary
    assert "10.5s" in summary


def test_format_error_message_uses_exception_text_or_type():
    assert format_error_message(RuntimeError("Library cublas64_12.dll is not found")) == (
        "Library cublas64_12.dll is not found"
    )
    assert format_error_message(RuntimeError()) == "RuntimeError"


def test_resolve_acceleration_settings_maps_gpu_to_cuda_float16():
    assert resolve_acceleration_settings("GPU") == ("cuda", "float16")
    assert resolve_acceleration_settings("CPU") == ("cpu", "int8")


def test_resolve_analysis_runtime_settings_can_force_cpu_for_imported_urls():
    assert resolve_analysis_runtime_settings("GPU", force_cpu=True) == ("cpu", "int8")
    assert resolve_analysis_runtime_settings("GPU", force_cpu=False) == ("cuda", "float16")


def test_parse_duration_label_accepts_seconds_dropdown_text():
    assert parse_duration_label("30s") == 30.0
    assert parse_duration_label(" 45 s ") == 45.0


def test_experimental_vlc_preview_is_off_by_default():
    assert not experimental_vlc_preview_enabled({}, runtime_available=lambda: True)


def test_experimental_vlc_preview_requires_flag_and_runtime():
    assert experimental_vlc_preview_enabled({"OPENCLIP_ENABLE_VLC_PREVIEW": "1"}, runtime_available=lambda: True)
    assert not experimental_vlc_preview_enabled({"OPENCLIP_ENABLE_VLC_PREVIEW": "1"}, runtime_available=lambda: False)


def test_copy_analysis_if_needed_skips_same_file(tmp_path: Path):
    analysis = tmp_path / "clip.analysis.json"
    analysis.write_text("{}", encoding="utf-8")

    copy_analysis_if_needed(analysis, analysis)

    assert analysis.read_text(encoding="utf-8") == "{}"


def test_is_supported_video_path_accepts_mp4_case_insensitive():
    assert is_supported_video_path(Path("clip.mp4"))
    assert is_supported_video_path(Path("clip.MP4"))
    assert not is_supported_video_path(Path("clip.mov"))


def test_format_file_details_includes_name_size_and_path(tmp_path: Path):
    video = tmp_path / "creator clip.mp4"
    video.write_bytes(b"0" * 2048)

    details = format_file_details(video)

    assert "creator clip.mp4" in details
    assert "2.0 KB" in details
    assert str(video) in details


def test_format_workflow_status_marks_active_step():
    assert format_workflow_status("Review") == "Upload > Analyze > [Review] > Export"
    assert format_workflow_status("Unknown") == "[Upload] > Analyze > Review > Export"


def test_initial_ui_state_values_match_reset_defaults():
    assert initial_ui_state_values() == {
        "status": "Choose an MP4 or paste in a URL to begin.",
        "workflow": "[Upload] > Analyze > Review > Export",
        "file": "No file selected  |  MP4 or URL",
        "url": "",
        "model": "tiny",
        "acceleration": "GPU",
        "max_clip": "30s",
        "sort": "Confidence",
    }
