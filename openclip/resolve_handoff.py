from __future__ import annotations

import json
from pathlib import Path


def write_resolve_handoff_script(
    analysis_path: str | Path,
    output_script_path: str | Path,
    frame_rate: float = 30,
) -> Path:
    analysis_path = Path(analysis_path)
    output_script_path = Path(output_script_path)
    analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
    source_path = Path(str(analysis["source"]))
    project_name = f"OpenClip - {source_path.stem or 'Analysis'}"
    clips = analysis.get("clips", [])

    script = _render_resolve_script(
        project_name=project_name,
        source_path=str(source_path),
        clips=clips,
        frame_rate=frame_rate,
    )
    output_script_path.parent.mkdir(parents=True, exist_ok=True)
    output_script_path.write_text(script, encoding="utf-8")
    return output_script_path


def _render_resolve_script(
    project_name: str,
    source_path: str,
    clips: list[dict[str, object]],
    frame_rate: float,
) -> str:
    clip_infos = []
    for clip in clips:
        start_seconds = float(clip["start"])
        end_seconds = float(clip["end"])
        clip_infos.append(
            {
                "rank": int(clip["rank"]),
                "clipId": str(clip.get("clip_id", "")),
                "title": str(clip["title"]),
                "score": int(clip["score"]),
                "markerName": f"Score {int(clip['score'])} - {clip['title']}",
                "detectionSource": str(clip.get("detection_source", "")),
                "contentType": str(clip.get("content_type", "")),
                "reason": str(clip.get("reason", "")),
                "transcript": str(clip.get("transcript", "")),
                "startSeconds": start_seconds,
                "endSeconds": end_seconds,
            }
        )

    return f'''#!/usr/bin/env python
import os
import re
import sys
import time


def load_resolve():
    try:
        import DaVinciResolveScript as bmd
    except ImportError:
        script_api = os.path.join(
            os.environ.get("PROGRAMDATA", r"C:\\ProgramData"),
            "Blackmagic Design",
            "DaVinci Resolve",
            "Support",
            "Developer",
            "Scripting",
            "Modules",
        )
        sys.path.append(script_api)
        import DaVinciResolveScript as bmd
    return bmd.scriptapp("Resolve")


def detect_source_fps(media_pool_item):
    properties = media_pool_item.GetClipProperty() or {{}}
    for key in ("FPS", "Frame Rate", "Video Frame Rate"):
        value = properties.get(key)
        if value:
            return parse_fps(value)
    return float(FRAME_RATE)


def parse_fps(value):
    text = str(value).strip().lower().replace("fps", "").strip()
    fraction = re.search(r"(\\d+(?:\\.\\d+)?)\\s*/\\s*(\\d+(?:\\.\\d+)?)", text)
    if fraction:
        return float(fraction.group(1)) / float(fraction.group(2))
    number = re.search(r"\\d+(?:\\.\\d+)?", text)
    if number:
        return float(number.group(0))
    if "/" in text:
        numerator, denominator = text.split("/", 1)
        return float(numerator) / float(denominator)
    return float(text)


PROJECT_NAME = {project_name!r}
TIMELINE_NAME = PROJECT_NAME + " Candidates " + time.strftime("%H%M%S")
SOURCE_PATH = {source_path!r}
FRAME_RATE = {frame_rate!r}
CLIPS = {clip_infos!r}


def main():
    resolve = load_resolve()
    if resolve is None:
        raise RuntimeError("DaVinci Resolve is not running or scripting is disabled.")

    project_manager = resolve.GetProjectManager()
    project = project_manager.LoadProject(PROJECT_NAME) or project_manager.CreateProject(PROJECT_NAME)
    if project is None:
        raise RuntimeError("Unable to load or create Resolve project: " + PROJECT_NAME)

    project.SetSetting("timelineFrameRate", str(FRAME_RATE))
    media_pool = project.GetMediaPool()
    media_storage = resolve.GetMediaStorage()
    imported = media_storage.AddItemListToMediaPool([SOURCE_PATH])
    if not imported:
        raise RuntimeError("Unable to import source media: " + SOURCE_PATH)

    source_item = imported[0]
    source_fps = detect_source_fps(source_item)
    project.SetSetting("timelineFrameRate", str(source_fps))
    timeline = media_pool.CreateEmptyTimeline(TIMELINE_NAME)
    if timeline is None:
        timeline = media_pool.GetCurrentTimeline()
    if timeline is None:
        raise RuntimeError("Unable to create candidate timeline.")
    project.SetCurrentTimeline(timeline)

    record_frame = 0
    for clip in CLIPS:
        start_frame = round(float(clip["startSeconds"]) * source_fps)
        end_frame = round(float(clip["endSeconds"]) * source_fps)
        subclip_info = {{
            "media": SOURCE_PATH,
            "startFrame": start_frame,
            "endFrame": end_frame,
        }}
        subclips = media_storage.AddItemListToMediaPool([subclip_info])
        if not subclips:
            raise RuntimeError("Unable to create candidate subclip rank " + str(clip["rank"]))
        subclip_item = subclips[0]
        subclip_item.SetName(f"OpenClip {{clip['rank']:02d}} - {{clip['title']}}")
        appended = media_pool.AppendToTimeline([subclip_item])
        if not appended:
            raise RuntimeError("Unable to append candidate clip rank " + str(clip["rank"]))
        marker_name = clip["markerName"]
        note_parts = []
        if clip.get("clipId"):
            note_parts.append("Clip ID: " + clip["clipId"])
        if clip.get("detectionSource"):
            note_parts.append("Detection Source: " + clip["detectionSource"])
        if clip.get("contentType"):
            note_parts.append("Content Type: " + clip["contentType"])
        if clip.get("reason"):
            note_parts.append("Reason: " + clip["reason"])
        if clip.get("transcript"):
            note_parts.append("Transcript: " + clip["transcript"])
        note = "\\n".join(note_parts)
        timeline.AddMarker(record_frame, "Green", marker_name, note, 1, f"openclip-rank-{{clip['rank']}}")
        record_frame += max(1, end_frame - start_frame)

    project_manager.SaveProject()
    print("OpenClip Resolve handoff complete:", PROJECT_NAME)


if __name__ == "__main__":
    main()
'''
