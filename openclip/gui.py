from __future__ import annotations

import json
import math
import os
import shutil
import threading
import time
import traceback
from dataclasses import dataclass
from pathlib import Path
from tkinter import END, LEFT, RIGHT, BOTH, X, filedialog, messagebox
import tkinter as tk
from tkinter import font as tkfont

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import pygame
from PIL import Image, ImageEnhance, ImageTk

from openclip.analyzer import analyze_video_file
from openclip.audio_queue import AudioPreviewQueue
from openclip.assets import app_asset_path
from openclip.branding import APP_SUBTITLE, APP_TITLE, app_icon_path, preferred_title_font
from openclip.clip_export import export_audio_pack, export_clip_pack
from openclip.glass_theme import render_frosted_surface
from openclip.layout import grid_position
from openclip.loading import loading_message_at
from openclip.mousewheel import bind_mousewheel_tree, mousewheel_scroll_units
from openclip.preview import VideoFrameReader, clip_duration, preview_size_for_width, slider_to_seconds
from openclip.resolve_launcher import run_resolve_handoff
from openclip.resolve_handoff import write_resolve_handoff_script
from openclip.review import (
    REVIEW_SORT_MODES,
    apply_review_bounds,
    apply_review_title,
    build_review_payload,
    prepare_review_clips,
    reject_review_clip,
    sort_review_clips,
    toggle_review_favorite,
)
from openclip.transcription import configure_huggingface_quiet_mode
from openclip.url_import import download_video_from_url, is_supported_video_url
from openclip.vlc_preview import EmbeddedVlcClipPlayer
from openclip.vlc_runtime import vlc_runtime_available
from openclip.video_preview_queue import VideoPreviewQueue


configure_huggingface_quiet_mode()
pygame.mixer.init()

COLORS = {
    "page": "#050505",
    "panel": "#f5f5f5",
    "panel_alt": "#ffffff",
    "glass": "#f7f7f7",
    "glass_soft": "#e7e7e7",
    "glass_lift": "#d6d6d6",
    "field": "#ffffff",
    "line": "#111111",
    "line_hot": "#dc2626",
    "line_white": "#ffffff",
    "text": "#090909",
    "muted": "#2b2b2b",
    "cyan": "#dc2626",
    "cyan_dark": "#7f1d1d",
    "blue": "#dc2626",
    "danger": "#b91c1c",
    "button_text": "#ffffff",
    "button_active": "#991b1b",
}

WORKFLOW_STEPS = ("Upload", "Analyze", "Review", "Export")
BACKGROUND_ASSET_CANDIDATES = ("background-2.png", "background.png")
DETAIL_PLACEHOLDER = "Select a clip after analysis to see score, reason, transcript, and review state."


def initial_ui_state_values() -> dict[str, str]:
    return {
        "status": "Choose an MP4 or paste in a URL to begin.",
        "workflow": format_workflow_status("Upload"),
        "file": "No file selected  |  MP4 or URL",
        "url": "",
        "model": "tiny",
        "acceleration": "GPU",
        "max_clip": "30s",
        "sort": "Confidence",
    }


@dataclass(frozen=True)
class SavePaths:
    analysis_path: Path
    resolve_script_path: Path


def build_save_paths(video_path: Path, selected_analysis_path: Path) -> SavePaths:
    stem = selected_analysis_path.stem
    if stem.endswith(".analysis"):
        stem = stem[: -len(".analysis")]
    return SavePaths(
        analysis_path=selected_analysis_path,
        resolve_script_path=selected_analysis_path.with_name(f"{stem}.resolve_handoff.py"),
    )


def format_clip_summary(clip: dict[str, object]) -> str:
    flags = ""
    if clip.get("favorite"):
        flags += " FAV"
    if clip.get("rejected"):
        flags += " REJECTED"
    elif not clip.get("export_selected", True):
        flags += " SKIP"
    return (
        f"#{clip.get('rank')}  Score {clip.get('score')}  "
        f"{clip.get('title')}  "
        f"{float(clip.get('start', 0)):.1f}s-{float(clip.get('end', 0)):.1f}s"
        f"{flags}"
    )


def format_error_message(exc: BaseException) -> str:
    message = str(exc).strip()
    return message if message else exc.__class__.__name__


def is_supported_video_path(path: str | Path) -> bool:
    return Path(path).suffix.lower() == ".mp4"


def format_file_details(path: str | Path) -> str:
    video_path = Path(path)
    parts = [video_path.name]
    if video_path.exists():
        parts.append(_format_bytes(video_path.stat().st_size))
    parts.append(str(video_path))
    return "  |  ".join(parts)


def format_workflow_status(active_step: str) -> str:
    active = active_step if active_step in WORKFLOW_STEPS else WORKFLOW_STEPS[0]
    return " > ".join(f"[{step}]" if step == active else step for step in WORKFLOW_STEPS)


def _format_bytes(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            if unit == "B":
                return f"{int(value)} B"
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} GB"


def resolve_acceleration_settings(label: str) -> tuple[str, str]:
    if label.upper() == "GPU":
        return "cuda", "float16"
    return "cpu", "int8"


def resolve_analysis_runtime_settings(label: str, force_cpu: bool = False) -> tuple[str, str]:
    if force_cpu:
        return "cpu", "int8"
    return resolve_acceleration_settings(label)


def parse_duration_label(label: str) -> float:
    normalized = label.lower().replace("seconds", "").replace("second", "").replace("s", "").strip()
    return float(normalized)


def experimental_vlc_preview_enabled(
    env: dict[str, str] | None = None,
    runtime_available=vlc_runtime_available,
) -> bool:
    values = env if env is not None else os.environ
    enabled = values.get("OPENCLIP_ENABLE_VLC_PREVIEW", "").strip().lower()
    if enabled not in {"1", "true", "yes", "on"}:
        return False
    return runtime_available()


def copy_analysis_if_needed(source: Path, destination: Path) -> None:
    if source.resolve() == destination.resolve():
        return
    shutil.copyfile(source, destination)


class OpenClipApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("OpenClip")
        self._set_window_icon()
        self.root.geometry("1280x760")
        self.root.minsize(1040, 650)
        self.root.configure(bg=COLORS["page"])
        self.background_source = self._load_background_source()
        self.background_label: tk.Label | None = None
        self.background_photo = None
        self.background_rendered_image = None
        self.background_size: tuple[int, int] | None = None
        self.glass_surface_specs: list[tuple[tk.Widget, tk.Label, float, float]] = []
        self.glass_refresh_after_id: str | None = None
        self.busy_frame: tk.Frame | None = None
        self.busy_spinner: tk.Canvas | None = None
        self.busy_after_id: str | None = None
        self.busy_tick = 0
        self.spinner_angle = 0
        self.audio_preview_queue = AudioPreviewQueue()
        self.video_preview_queue = VideoPreviewQueue()
        self.audio_poll_after_id: str | None = None
        self.video_poll_after_id: str | None = None
        self.pending_audio_cards: set[ClipPreviewCard] = set()
        self.pending_video_cards: set[ClipPreviewCard] = set()
        self.vlc_preview_enabled = experimental_vlc_preview_enabled()

        self.selected_video: Path | None = None
        self.force_cpu_analysis = False
        self.analysis_path: Path | None = None
        self.resolve_script_path: Path | None = None
        self.analysis_payload: dict[str, object] | None = None
        self.clips: list[dict[str, object]] = []
        self.preview_cards: list[ClipPreviewCard] = []
        self.clip_selection_vars: list[tk.BooleanVar] = []

        initial_state = initial_ui_state_values()
        self.status_var = tk.StringVar(value=initial_state["status"])
        self.busy_text_var = tk.StringVar(value="")
        self.workflow_var = tk.StringVar(value=initial_state["workflow"])
        self.file_var = tk.StringVar(value=initial_state["file"])
        self.url_var = tk.StringVar(value=initial_state["url"])
        self.model_var = tk.StringVar(value=initial_state["model"])
        self.acceleration_var = tk.StringVar(value=initial_state["acceleration"])
        self.max_clip_var = tk.StringVar(value=initial_state["max_clip"])
        self.sort_var = tk.StringVar(value=initial_state["sort"])

        self._build()

    def _set_window_icon(self) -> None:
        icon_path = app_icon_path()
        if icon_path is None:
            return
        try:
            self.root.iconbitmap(default=str(icon_path))
        except tk.TclError:
            pass

    def _load_background_source(self):
        background_path = next(
            (path for name in BACKGROUND_ASSET_CANDIDATES if (path := app_asset_path(name)) is not None),
            None,
        )
        if background_path is None:
            return None
        try:
            image = Image.open(background_path).convert("RGB")
            image = ImageEnhance.Brightness(image).enhance(0.68)
            return ImageEnhance.Contrast(image).enhance(1.22)
        except OSError:
            return None

    def _install_background_layer(self) -> None:
        if self.background_source is None:
            return
        self.background_label = tk.Label(self.root, bd=0)
        self.background_label.place(x=0, y=0, relwidth=1, relheight=1)
        self.root.bind("<Configure>", self._refresh_background_layer)
        self.root.after(0, self._refresh_background_layer)

    def _refresh_background_layer(self, _event=None) -> None:
        if self.background_label is None or self.background_source is None:
            return
        width = self.root.winfo_width()
        height = self.root.winfo_height()
        if width < 10 or height < 10 or self.background_size == (width, height):
            return
        self.background_size = (width, height)
        source_width, source_height = self.background_source.size
        scale = max(width / source_width, height / source_height)
        resized_size = (max(1, int(source_width * scale)), max(1, int(source_height * scale)))
        resized = self.background_source.resize(resized_size, Image.Resampling.LANCZOS)
        left = max(0, (resized_size[0] - width) // 2)
        top = max(0, (resized_size[1] - height) // 2)
        cropped = resized.crop((left, top, left + width, top + height))
        self.background_rendered_image = cropped
        self.background_photo = ImageTk.PhotoImage(cropped)
        self.background_label.configure(image=self.background_photo)
        self.background_label.lower()
        self._schedule_glass_refresh()

    def _install_glass_surface(self, widget: tk.Widget, opacity: float = 0.18, blur_radius: float = 8) -> None:
        if self.background_source is None:
            return
        surface = tk.Label(widget, bd=0, highlightthickness=0)
        surface.place(x=0, y=0, relwidth=1, relheight=1)
        surface.lower()
        self.glass_surface_specs.append((widget, surface, opacity, blur_radius))
        widget.bind("<Configure>", lambda _event: self._schedule_glass_refresh(), add="+")
        self.root.after(0, self._schedule_glass_refresh)

    def _schedule_glass_refresh(self) -> None:
        if self.background_rendered_image is None or self.glass_refresh_after_id is not None:
            return
        self.glass_refresh_after_id = self.root.after(70, self._refresh_glass_surfaces)

    def _refresh_glass_surfaces(self) -> None:
        self.glass_refresh_after_id = None
        if self.background_rendered_image is None:
            return
        live_specs: list[tuple[tk.Widget, tk.Label, float, float]] = []
        for widget, surface, opacity, blur_radius in self.glass_surface_specs:
            try:
                if not widget.winfo_exists() or not surface.winfo_exists():
                    continue
                width = widget.winfo_width()
                height = widget.winfo_height()
                if width < 2 or height < 2:
                    live_specs.append((widget, surface, opacity, blur_radius))
                    continue
                x = widget.winfo_rootx() - self.root.winfo_rootx()
                y = widget.winfo_rooty() - self.root.winfo_rooty()
                image = render_frosted_surface(
                    self.background_rendered_image,
                    widget_bounds=(x, y, width, height),
                    tint=COLORS["glass"],
                    opacity=opacity,
                    blur_radius=blur_radius,
                    contrast=0.62,
                )
                photo = ImageTk.PhotoImage(image)
                surface.configure(image=photo)
                surface.image = photo
                surface.lower()
                live_specs.append((widget, surface, opacity, blur_radius))
            except tk.TclError:
                continue
        self.glass_surface_specs = live_specs

    def _build(self) -> None:
        self._install_background_layer()
        shell = self.root

        self.title_canvas = self._build_title_canvas(shell)
        self.title_canvas.pack(anchor="w", padx=24, pady=(22, 0))

        subtitle = tk.Label(
            shell,
            text=APP_SUBTITLE,
            bg=COLORS["page"],
            fg=COLORS["line_white"],
            font=("Segoe UI", 11),
        )
        subtitle.pack(anchor="w", padx=26, pady=(0, 18))

        controls = tk.Frame(shell, bg=COLORS["glass"], bd=0, padx=16, pady=16, highlightthickness=1)
        controls.configure(highlightbackground=COLORS["line"], highlightcolor=COLORS["line_hot"])
        self._install_glass_surface(controls, opacity=0.22, blur_radius=24)
        controls.pack(fill=X, padx=24)

        self.upload_button = self._button(controls, "Upload File", self.choose_file)
        self.upload_button.pack(side=LEFT)

        self.start_button = self._button(controls, "Start", self.start_analysis)
        self.start_button.pack(side=LEFT, padx=(10, 0))

        self.reset_button = self._button(controls, "Reset", self.reset_app)
        self.reset_button.pack(side=LEFT, padx=(10, 0))

        self.save_button = self._button(controls, "Save", self.save_results)
        self.save_button.configure(state="disabled")
        self.save_button.pack(side=LEFT, padx=(10, 0))

        self.export_clips_button = self._button(controls, "Export Clips", self.export_clips)
        self.export_clips_button.configure(state="disabled")
        self.export_clips_button.pack(side=LEFT, padx=(10, 0))

        self.export_audio_button = self._button(controls, "Export Audio", self.export_audio)
        self.export_audio_button.configure(state="disabled")
        self.export_audio_button.pack(side=LEFT, padx=(10, 0))

        self.open_resolve_button = self._button(controls, "Open in Resolve", self.open_in_resolve)
        self.open_resolve_button.configure(state="disabled")
        self.open_resolve_button.pack(side=LEFT, padx=(10, 0))

        model_label = tk.Label(controls, text="Model", bg=COLORS["glass"], fg=COLORS["muted"], font=("Segoe UI", 10))
        model_label.pack(side=LEFT, padx=(22, 6))
        model_menu = tk.OptionMenu(controls, self.model_var, "tiny", "base", "small", "medium")
        model_menu.configure(bg=COLORS["field"], fg=COLORS["text"], activebackground=COLORS["glass_soft"], activeforeground=COLORS["text"])
        model_menu["menu"].configure(bg=COLORS["field"], fg=COLORS["text"])
        model_menu.pack(side=LEFT)

        accel_label = tk.Label(
            controls,
            text="Acceleration",
            bg=COLORS["glass"],
            fg=COLORS["muted"],
            font=("Segoe UI", 10),
        )
        accel_label.pack(side=LEFT, padx=(22, 6))
        accel_menu = tk.OptionMenu(controls, self.acceleration_var, "GPU", "CPU")
        accel_menu.configure(bg=COLORS["field"], fg=COLORS["text"], activebackground=COLORS["glass_soft"], activeforeground=COLORS["text"])
        accel_menu["menu"].configure(bg=COLORS["field"], fg=COLORS["text"])
        accel_menu.pack(side=LEFT)

        max_clip_label = tk.Label(
            controls,
            text="Max Clip",
            bg=COLORS["glass"],
            fg=COLORS["muted"],
            font=("Segoe UI", 10),
        )
        max_clip_label.pack(side=LEFT, padx=(22, 6))
        max_clip_menu = tk.OptionMenu(controls, self.max_clip_var, "30s", "45s", "60s", "90s")
        max_clip_menu.configure(bg=COLORS["field"], fg=COLORS["text"], activebackground=COLORS["glass_soft"], activeforeground=COLORS["text"])
        max_clip_menu["menu"].configure(bg=COLORS["field"], fg=COLORS["text"])
        max_clip_menu.pack(side=LEFT)

        url_controls = tk.Frame(shell, bg=COLORS["glass"], bd=0, padx=16, pady=10, highlightthickness=1)
        url_controls.configure(highlightbackground=COLORS["line"], highlightcolor=COLORS["line_hot"])
        self._install_glass_surface(url_controls, opacity=0.18, blur_radius=24)
        url_controls.pack(fill=X, padx=24, pady=(8, 0))

        url_label = tk.Label(
            url_controls,
            text="URL",
            bg=COLORS["glass"],
            fg=COLORS["muted"],
            font=("Segoe UI", 10),
        )
        url_label.pack(side=LEFT, padx=(0, 8))
        self.url_entry = tk.Entry(
            url_controls,
            textvariable=self.url_var,
            bg=COLORS["field"],
            fg=COLORS["text"],
            insertbackground=COLORS["text"],
            relief="flat",
            font=("Segoe UI", 10),
        )
        self.url_entry.pack(side=LEFT, fill=X, expand=True)
        self.url_entry.bind("<Return>", lambda _event: self.import_url())
        self.import_url_button = self._button(url_controls, "Import URL", self.import_url)
        self.import_url_button.pack(side=LEFT, padx=(10, 0))

        self.workflow_label = tk.Label(
            shell,
            textvariable=self.workflow_var,
            bg=COLORS["page"],
            fg=COLORS["line_white"],
            font=("Segoe UI", 10, "bold"),
            anchor="w",
        )
        self.workflow_label.pack(fill=X, padx=26, pady=(12, 2))

        self.file_label = tk.Label(
            shell,
            textvariable=self.file_var,
            bg=COLORS["page"],
            fg=COLORS["line_white"],
            font=("Segoe UI", 10),
            anchor="w",
        )
        self.file_label.pack(fill=X, padx=26, pady=(0, 4))

        self.status_label = tk.Label(
            shell,
            textvariable=self.status_var,
            bg=COLORS["page"],
            fg=COLORS["line_hot"],
            font=("Segoe UI", 10, "bold"),
            anchor="w",
        )
        self.status_label.pack(fill=X, padx=26, pady=(0, 14))
        self._build_busy_strip(shell)

        left_panel = tk.Frame(shell, bg=COLORS["glass"], padx=12, pady=12, highlightthickness=1, width=300)
        left_panel.configure(highlightbackground=COLORS["line"], highlightcolor=COLORS["line_hot"])
        self._install_glass_surface(left_panel, opacity=0.24, blur_radius=24)
        left_panel.pack(side=LEFT, fill=BOTH, padx=(24, 0), pady=(0, 22))
        left_panel.pack_propagate(False)

        list_title = tk.Label(
            left_panel,
            text="Candidate Clips",
            bg=COLORS["glass"],
            fg=COLORS["text"],
            font=("Segoe UI", 13, "bold"),
            anchor="w",
        )
        list_title.pack(fill=X, pady=(0, 8))

        self.clip_list = tk.Listbox(
            left_panel,
            bg=COLORS["field"],
            fg=COLORS["text"],
            selectbackground=COLORS["cyan"],
            selectforeground=COLORS["button_text"],
            highlightthickness=0,
            relief="flat",
            font=("Consolas", 10),
            activestyle="none",
        )
        self.clip_list.pack(fill=BOTH, expand=True)
        self.clip_list.bind("<<ListboxSelect>>", self.show_selected_clip)

        right_panel = tk.Frame(shell, bg=COLORS["glass"], padx=12, pady=12, highlightthickness=1)
        right_panel.configure(highlightbackground=COLORS["line"], highlightcolor=COLORS["line_hot"])
        self._install_glass_surface(right_panel, opacity=0.22, blur_radius=24)
        right_panel.pack(side=RIGHT, fill=BOTH, expand=True, padx=(14, 24), pady=(0, 22))

        review_header = tk.Frame(right_panel, bg=COLORS["glass"])
        review_header.pack(fill=X, pady=(0, 8))

        preview_title = tk.Label(
            review_header,
            text="Clip Review",
            bg=COLORS["glass"],
            fg=COLORS["text"],
            font=("Segoe UI", 13, "bold"),
            anchor="w",
        )
        preview_title.pack(side=LEFT, fill=X, expand=True)

        sort_label = tk.Label(
            review_header,
            text="Sort",
            bg=COLORS["glass"],
            fg=COLORS["muted"],
            font=("Segoe UI", 10),
        )
        sort_label.pack(side=LEFT, padx=(8, 6))
        sort_menu = tk.OptionMenu(review_header, self.sort_var, *REVIEW_SORT_MODES, command=self._sort_review_clips)
        sort_menu.configure(
            bg=COLORS["field"],
            fg=COLORS["text"],
            activebackground=COLORS["glass_soft"],
            activeforeground=COLORS["text"],
        )
        sort_menu["menu"].configure(bg=COLORS["field"], fg=COLORS["text"])
        sort_menu.pack(side=LEFT)

        rerun_button = tk.Button(
            review_header,
            text="Re-run",
            command=self.start_analysis,
            bg=COLORS["glass_soft"],
            fg=COLORS["text"],
            activebackground=COLORS["glass_lift"],
            activeforeground=COLORS["text"],
            bd=0,
            padx=10,
            pady=5,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        rerun_button.pack(side=LEFT, padx=(8, 0))

        review_hint = tk.Label(
            right_panel,
            text="Rename, trim, favorite, reject, or sort before exporting.",
            bg=COLORS["glass"],
            fg=COLORS["muted"],
            font=("Segoe UI", 9),
            anchor="w",
        )
        review_hint.pack(fill=X, pady=(0, 6))

        self.preview_canvas = tk.Canvas(
            right_panel,
            bg=COLORS["glass"],
            highlightthickness=0,
            height=330,
        )
        self.preview_scrollbar = tk.Scrollbar(
            right_panel,
            orient="vertical",
            command=self.preview_canvas.yview,
            bg=COLORS["glass"],
            troughcolor=COLORS["field"],
            activebackground=COLORS["line_hot"],
        )
        self.preview_canvas.configure(yscrollcommand=self.preview_scrollbar.set)
        self.preview_canvas.pack(side=LEFT, fill=BOTH, expand=True, pady=(0, 12))
        self.preview_scrollbar.pack(side=RIGHT, fill="y", pady=(0, 12))
        self.preview_frame = tk.Frame(self.preview_canvas, bg=COLORS["glass"])
        self._install_glass_surface(self.preview_frame, opacity=0.20, blur_radius=24)
        self.preview_window = self.preview_canvas.create_window((0, 0), window=self.preview_frame, anchor="nw")
        self.preview_frame.bind("<Configure>", self._update_preview_scroll_region)
        self.preview_canvas.bind("<Configure>", self._update_preview_width)
        bind_mousewheel_tree(self.preview_canvas, self._scroll_preview_grid)

        detail_title = tk.Label(
            right_panel,
            text="Moment Details",
            bg=COLORS["glass"],
            fg=COLORS["text"],
            font=("Segoe UI", 13, "bold"),
            anchor="w",
        )
        detail_title.pack(fill=X, pady=(0, 8))

        self.detail_text = tk.Text(
            right_panel,
            bg=COLORS["field"],
            fg=COLORS["text"],
            insertbackground=COLORS["text"],
            relief="flat",
            wrap="word",
            font=("Segoe UI", 10),
            padx=12,
            pady=12,
        )
        self.detail_text.pack(fill=BOTH, expand=True)
        self.detail_text.insert("1.0", DETAIL_PLACEHOLDER)
        self.detail_text.configure(state="disabled")

    def _build_busy_strip(self, parent: tk.Widget) -> None:
        self.busy_frame = tk.Frame(parent, bg=COLORS["glass"], padx=12, pady=8, highlightthickness=1)
        self.busy_frame.configure(highlightbackground=COLORS["line_hot"], highlightcolor=COLORS["line_hot"])
        self._install_glass_surface(self.busy_frame, opacity=0.22, blur_radius=24)
        self.busy_spinner = tk.Canvas(
            self.busy_frame,
            width=24,
            height=24,
            bg=COLORS["glass"],
            highlightthickness=0,
        )
        self.busy_spinner.pack(side=LEFT)
        text = tk.Label(
            self.busy_frame,
            textvariable=self.busy_text_var,
            bg=COLORS["glass"],
            fg=COLORS["line_hot"],
            font=("Segoe UI", 10, "bold"),
            anchor="w",
        )
        text.pack(side=LEFT, fill=X, expand=True, padx=(10, 0))

    def _show_busy_strip(self) -> None:
        if self.busy_frame is None:
            return
        if self.busy_after_id is not None:
            try:
                self.root.after_cancel(self.busy_after_id)
            except tk.TclError:
                pass
            self.busy_after_id = None
        self.busy_tick = 0
        self.spinner_angle = 0
        self.busy_text_var.set(loading_message_at(0))
        if not self.busy_frame.winfo_manager():
            self.busy_frame.pack(fill=X, padx=24, pady=(0, 14), after=self.status_label)
        self._animate_busy_strip()

    def _hide_busy_strip(self) -> None:
        if self.busy_after_id is not None:
            try:
                self.root.after_cancel(self.busy_after_id)
            except tk.TclError:
                pass
            self.busy_after_id = None
        if self.busy_spinner is not None:
            self.busy_spinner.delete("all")
        if self.busy_frame is not None and self.busy_frame.winfo_manager():
            self.busy_frame.pack_forget()

    def _animate_busy_strip(self) -> None:
        if self.busy_frame is None or not self.busy_frame.winfo_manager():
            self.busy_after_id = None
            return
        self._draw_busy_spinner()
        if self.busy_tick % 14 == 0:
            self.busy_text_var.set(loading_message_at(self.busy_tick // 14))
        self.busy_tick += 1
        self.spinner_angle = (self.spinner_angle + 28) % 360
        self.busy_after_id = self.root.after(120, self._animate_busy_strip)

    def _draw_busy_spinner(self) -> None:
        if self.busy_spinner is None:
            return
        self.busy_spinner.delete("all")
        colors = ("#fff1f2", "#ffe4e6", "#fecdd3", "#fb7185", "#ef4444", "#dc2626", "#7f1d1d", "#3b070b")
        center = 12
        for index, color in enumerate(colors):
            angle = math.radians(self.spinner_angle + index * 45)
            inner = 4
            outer = 10
            x1 = center + math.cos(angle) * inner
            y1 = center + math.sin(angle) * inner
            x2 = center + math.cos(angle) * outer
            y2 = center + math.sin(angle) * outer
            self.busy_spinner.create_line(x1, y1, x2, y2, fill=color, width=2, capstyle="round")

    def _button(self, parent: tk.Widget, text: str, command) -> tk.Button:
        return tk.Button(
            parent,
            text=text,
            command=command,
            bg=COLORS["cyan"],
            fg=COLORS["button_text"],
            activebackground=COLORS["button_active"],
            activeforeground=COLORS["button_text"],
            disabledforeground=COLORS["button_text"],
            bd=0,
            padx=18,
            pady=9,
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
        )

    def _build_title_canvas(self, parent: tk.Widget) -> tk.Canvas:
        family = preferred_title_font(tkfont.families(parent))
        canvas = tk.Canvas(parent, width=320, height=68, bg=COLORS["page"], highlightthickness=0)
        title_font = (family, 36, "bold")

        # Keep the wordmark readable first; the offsets are just a soft glass glow.
        canvas.create_text(18, 42, text=APP_TITLE, fill="#24060a", font=title_font, anchor="w")
        canvas.create_text(16, 40, text=APP_TITLE, fill="#dc2626", font=title_font, anchor="w")
        canvas.create_text(14, 38, text=APP_TITLE, fill="#fff5f6", font=title_font, anchor="w")
        return canvas

    def choose_file(self) -> None:
        selected = filedialog.askopenfilename(
            title="Choose an MP4",
            filetypes=[("MP4 video", "*.mp4 *.MP4"), ("All files", "*.*")],
        )
        if not selected:
            return
        selected_path = Path(selected)
        if not is_supported_video_path(selected_path):
            self.workflow_var.set(format_workflow_status("Upload"))
            self.status_var.set("Upload error. Choose an MP4 file.")
            messagebox.showerror("OpenClip", "OpenClip currently supports MP4 files.")
            return
        self._select_video_path(selected_path, "Ready. Press Start to analyze.", force_cpu=False)

    def _select_video_path(self, selected_path: Path, status: str, force_cpu: bool = False) -> None:
        self.selected_video = selected_path
        self.force_cpu_analysis = force_cpu
        if force_cpu:
            self.acceleration_var.set("CPU")
        self.workflow_var.set(format_workflow_status("Analyze"))
        self.file_var.set(format_file_details(self.selected_video))
        self.status_var.set(status)
        self.save_button.configure(state="disabled")
        self.export_clips_button.configure(state="disabled")
        self.export_audio_button.configure(state="disabled")
        self.open_resolve_button.configure(state="disabled")
        self._clear_results()

    def import_url(self) -> None:
        url = self.url_var.get().strip()
        if not is_supported_video_url(url):
            self.workflow_var.set(format_workflow_status("Upload"))
            self.status_var.set("URL import error. Enter a public video URL.")
            messagebox.showerror("OpenClip", "Enter a public video URL that starts with http:// or https://.")
            return

        self.workflow_var.set(format_workflow_status("Upload"))
        self._set_busy(True)
        self.status_var.set("Importing video from URL...")
        self._clear_results()
        self._show_busy_strip()
        thread = threading.Thread(target=self._import_url_worker, args=(url,), daemon=True)
        thread.start()

    def _import_url_worker(self, url: str) -> None:
        try:
            result = download_video_from_url(url, Path.cwd() / "downloads")
            self.root.after(0, lambda: self._url_import_done(result.path, result.title))
        except Exception as exc:
            error_text = format_error_message(exc)
            log_path = self._write_error_log(exc)
            self.root.after(0, lambda: self._url_import_failed(error_text, log_path))

    def _url_import_done(self, video_path: Path, title: str) -> None:
        self._hide_busy_strip()
        self._set_busy(False)
        if not is_supported_video_path(video_path):
            self.workflow_var.set(format_workflow_status("Upload"))
            self.status_var.set("URL import failed.")
            messagebox.showerror("OpenClip", f"Downloaded file is not an MP4:\n{video_path}")
            return
        self._select_video_path(
            video_path,
            f"Imported {title}. URL imports use CPU analysis for stability. Press Start to analyze.",
            force_cpu=True,
        )

    def _url_import_failed(self, error_text: str, log_path: Path) -> None:
        self.workflow_var.set(format_workflow_status("Upload"))
        self.status_var.set("URL import failed.")
        self._hide_busy_strip()
        self._set_busy(False)
        messagebox.showerror("OpenClip", f"{error_text}\n\nLog: {log_path}")

    def start_analysis(self) -> None:
        if self.selected_video is None:
            messagebox.showwarning("OpenClip", "Choose an MP4 first.")
            return

        self.workflow_var.set(format_workflow_status("Analyze"))
        self._set_busy(True)
        self.status_var.set("Reading video and finding highlights. First run can take a while while the model loads.")
        self._clear_results()
        self._show_busy_strip()
        thread = threading.Thread(target=self._analyze_worker, daemon=True)
        thread.start()

    def _analyze_worker(self) -> None:
        assert self.selected_video is not None
        output_dir = Path.cwd() / "outputs"
        output_path = output_dir / f"{self.selected_video.stem}.analysis.json"
        try:
            device, compute_type = resolve_analysis_runtime_settings(
                self.acceleration_var.get(),
                force_cpu=self.force_cpu_analysis,
            )
            result = analyze_video_file(
                self.selected_video,
                output_path,
                top=10,
                max_seconds=parse_duration_label(self.max_clip_var.get()),
                model_name=self.model_var.get(),
                device=device,
                compute_type=compute_type,
            )
            payload = result.to_dict()
            self.root.after(0, lambda: self._analysis_done(output_path, payload))
        except Exception as exc:
            error_text = format_error_message(exc)
            log_path = self._write_error_log(exc)
            self.root.after(0, lambda: self._analysis_failed(error_text, log_path))

    def _analysis_done(self, output_path: Path, payload: dict[str, object]) -> None:
        self.analysis_path = output_path
        self.analysis_payload = payload
        self.clips = prepare_review_clips(list(payload.get("clips", [])))
        self._refresh_clip_views()
        self._hide_busy_strip()
        self.workflow_var.set(format_workflow_status("Review"))
        self.status_var.set(
            f"Found {len(self.clips)} candidate clips. Review, then Export Clips, Export Audio, or Open in Resolve."
        )
        self.save_button.configure(state="normal")
        self.export_clips_button.configure(state="normal")
        self.export_audio_button.configure(state="normal")
        self.open_resolve_button.configure(state="normal")
        self._set_busy(False)

    def _analysis_failed(self, error_text: str, log_path: Path) -> None:
        self.workflow_var.set(format_workflow_status("Analyze"))
        self.status_var.set("Analysis failed.")
        self._hide_busy_strip()
        self._set_busy(False)
        messagebox.showerror("OpenClip", f"{error_text}\n\nLog: {log_path}")

    def show_selected_clip(self, _event=None) -> None:
        selection = self.clip_list.curselection()
        if not selection:
            return
        clip = self.clips[selection[0]]
        detail = (
            f"{clip.get('title')}\n\n"
            f"Clip ID: {clip.get('clip_id', 'n/a')}\n"
            f"Rank: {clip.get('rank')}\n"
            f"Score: {clip.get('score')}\n"
            f"Confidence: {clip.get('confidence', clip.get('score'))}\n"
            f"Time: {clip.get('start')}s - {clip.get('end')}s\n"
            f"Duration: {clip.get('duration', 'n/a')}s\n"
            f"Detection Source: {clip.get('detection_source', 'n/a')}\n"
            f"Content Type: {clip.get('content_type', 'n/a')}\n"
            f"Favorite: {'yes' if clip.get('favorite') else 'no'}\n"
            f"Export Selected: {'no' if clip.get('rejected') else ('yes' if clip.get('export_selected', True) else 'no')}\n"
            f"Rejected: {'yes' if clip.get('rejected') else 'no'}\n"
            f"Type: {clip.get('type')}\n\n"
            f"Reason:\n{clip.get('reason')}\n\n"
            f"Transcript:\n{clip.get('transcript')}"
        )
        self.detail_text.configure(state="normal")
        self.detail_text.delete("1.0", END)
        self.detail_text.insert("1.0", detail)
        self.detail_text.configure(state="disabled")

    def save_results(self) -> None:
        if self.selected_video is None or self.analysis_path is None:
            messagebox.showwarning("OpenClip", "Run analysis before saving.")
            return

        selected = filedialog.asksaveasfilename(
            title="Save OpenClip analysis",
            defaultextension=".json",
            initialfile=f"{self.selected_video.stem}.analysis.json",
            filetypes=[("OpenClip analysis", "*.json"), ("All files", "*.*")],
        )
        if not selected:
            return

        paths = build_save_paths(self.selected_video, Path(selected))
        paths.analysis_path.parent.mkdir(parents=True, exist_ok=True)
        copy_analysis_if_needed(self.analysis_path, paths.analysis_path)
        selected_analysis_path = self._write_selected_analysis(paths.analysis_path)
        write_resolve_handoff_script(selected_analysis_path, paths.resolve_script_path)
        self.analysis_path = paths.analysis_path
        self.resolve_script_path = paths.resolve_script_path
        self.workflow_var.set(format_workflow_status("Export"))
        self.status_var.set(f"Saved analysis and Resolve handoff to {paths.analysis_path.parent}")
        messagebox.showinfo(
            "OpenClip",
            "Saved analysis JSON and Resolve handoff script.",
        )
        self.open_resolve_button.configure(state="normal")

    def export_clips(self) -> None:
        if self.selected_video is None or self.analysis_payload is None:
            messagebox.showwarning("OpenClip", "Run analysis before exporting clips.")
            return

        filtered = build_review_payload(self.analysis_payload, self.clips)
        selected_clips = list(filtered.get("clips", []))
        if not selected_clips:
            messagebox.showwarning("OpenClip", "No clips are selected for export.")
            return

        selected_parent = filedialog.askdirectory(
            title="Choose folder for exported clips",
            initialdir=str(self.selected_video.parent),
        )
        if not selected_parent:
            return

        self.workflow_var.set(format_workflow_status("Export"))
        self._set_busy(True)
        self.status_var.set("Exporting selected clips as editor-friendly MP4 files...")
        self._show_busy_strip()
        thread = threading.Thread(
            target=self._export_clips_worker,
            args=(self.selected_video, selected_clips, Path(selected_parent)),
            daemon=True,
        )
        thread.start()

    def _export_clips_worker(
        self,
        source_video: Path,
        selected_clips: list[dict[str, object]],
        output_parent: Path,
    ) -> None:
        try:
            result = export_clip_pack(source_video, selected_clips, output_parent=output_parent)
            self.root.after(0, lambda: self._export_clips_done(result.folder, len(result.clip_files)))
        except Exception as exc:
            error_text = format_error_message(exc)
            log_path = self._write_error_log(exc)
            self.root.after(0, lambda: self._export_clips_failed(error_text, log_path))

    def _export_clips_done(self, folder: Path, clip_count: int) -> None:
        self.status_var.set(f"Exported {clip_count} MP4 clips to {folder}")
        self._hide_busy_strip()
        self._set_busy(False)
        self.save_button.configure(state="normal")
        self.export_clips_button.configure(state="normal")
        self.export_audio_button.configure(state="normal")
        self.open_resolve_button.configure(state="normal")
        messagebox.showinfo("OpenClip", f"Exported {clip_count} clips.\n\nFolder:\n{folder}")

    def _export_clips_failed(self, error_text: str, log_path: Path) -> None:
        self.status_var.set("Clip export failed.")
        self._hide_busy_strip()
        self._set_busy(False)
        if self.analysis_path is not None:
            self.save_button.configure(state="normal")
            self.export_clips_button.configure(state="normal")
            self.export_audio_button.configure(state="normal")
            self.open_resolve_button.configure(state="normal")
        messagebox.showerror("OpenClip", f"{error_text}\n\nLog: {log_path}")

    def export_audio(self) -> None:
        if self.selected_video is None or self.analysis_payload is None:
            messagebox.showwarning("OpenClip", "Run analysis before exporting audio.")
            return

        filtered = build_review_payload(self.analysis_payload, self.clips)
        selected_clips = list(filtered.get("clips", []))
        if not selected_clips:
            messagebox.showwarning("OpenClip", "No clips are selected for audio export.")
            return

        selected_parent = filedialog.askdirectory(
            title="Choose folder for exported audio",
            initialdir=str(self.selected_video.parent),
        )
        if not selected_parent:
            return

        self.workflow_var.set(format_workflow_status("Export"))
        self._set_busy(True)
        self.status_var.set("Exporting selected clips as audio-only WAV files...")
        self._show_busy_strip()
        thread = threading.Thread(
            target=self._export_audio_worker,
            args=(self.selected_video, selected_clips, Path(selected_parent)),
            daemon=True,
        )
        thread.start()

    def _export_audio_worker(
        self,
        source_video: Path,
        selected_clips: list[dict[str, object]],
        output_parent: Path,
    ) -> None:
        try:
            result = export_audio_pack(source_video, selected_clips, output_parent=output_parent)
            self.root.after(0, lambda: self._export_audio_done(result.folder, len(result.audio_files)))
        except Exception as exc:
            error_text = format_error_message(exc)
            log_path = self._write_error_log(exc)
            self.root.after(0, lambda: self._export_audio_failed(error_text, log_path))

    def _export_audio_done(self, folder: Path, audio_count: int) -> None:
        self.status_var.set(f"Exported {audio_count} WAV audio clips to {folder}")
        self._hide_busy_strip()
        self._set_busy(False)
        self.save_button.configure(state="normal")
        self.export_clips_button.configure(state="normal")
        self.export_audio_button.configure(state="normal")
        self.open_resolve_button.configure(state="normal")
        messagebox.showinfo("OpenClip", f"Exported {audio_count} audio clips.\n\nFolder:\n{folder}")

    def _export_audio_failed(self, error_text: str, log_path: Path) -> None:
        self.status_var.set("Audio export failed.")
        self._hide_busy_strip()
        self._set_busy(False)
        if self.analysis_path is not None:
            self.save_button.configure(state="normal")
            self.export_clips_button.configure(state="normal")
            self.export_audio_button.configure(state="normal")
            self.open_resolve_button.configure(state="normal")
        messagebox.showerror("OpenClip", f"{error_text}\n\nLog: {log_path}")

    def open_in_resolve(self) -> None:
        if self.analysis_path is None:
            messagebox.showwarning("OpenClip", "Run analysis before opening Resolve.")
            return
        try:
            script_path = self._ensure_resolve_script()
        except Exception as exc:
            log_path = self._write_error_log(exc)
            messagebox.showerror("OpenClip", f"{format_error_message(exc)}\n\nLog: {log_path}")
            return

        self.workflow_var.set(format_workflow_status("Export"))
        self._set_busy(True)
        self.status_var.set("Opening DaVinci Resolve and sending candidate clips...")
        self._show_busy_strip()
        thread = threading.Thread(target=self._open_resolve_worker, args=(script_path,), daemon=True)
        thread.start()

    def _ensure_resolve_script(self) -> Path:
        assert self.analysis_path is not None
        selected_analysis_path = self._write_selected_analysis(self.analysis_path)
        script_path = selected_analysis_path.with_suffix(".resolve_handoff.py")
        self.resolve_script_path = write_resolve_handoff_script(selected_analysis_path, script_path)
        return self.resolve_script_path

    def _write_selected_analysis(self, base_analysis_path: Path) -> Path:
        if self.analysis_payload is None:
            raise RuntimeError("No analysis payload is loaded.")
        filtered = build_review_payload(self.analysis_payload, self.clips)
        selected_path = base_analysis_path.with_suffix(".selected.analysis.json")
        selected_path.write_text(json.dumps(filtered, indent=2), encoding="utf-8")
        return selected_path

    def _refresh_clip_views(self, select_clip_id: str | None = None) -> None:
        self.clip_list.delete(0, END)
        for clip in self.clips:
            self.clip_list.insert(END, format_clip_summary(clip))
        self._build_preview_cards()
        if not self.clips:
            self.show_selected_clip()
            return
        index = 0
        if select_clip_id:
            for candidate_index, clip in enumerate(self.clips):
                if clip.get("clip_id") == select_clip_id:
                    index = candidate_index
                    break
        self.clip_list.selection_set(index)
        self.clip_list.see(index)
        self.show_selected_clip()

    def _current_selected_clip_id(self) -> str | None:
        selection = self.clip_list.curselection()
        if not selection:
            return None
        return str(self.clips[selection[0]].get("clip_id", ""))

    def _sort_review_clips(self, _mode=None) -> None:
        selected_id = self._current_selected_clip_id()
        self.clips = sort_review_clips(self.clips, self.sort_var.get())
        self._refresh_clip_views(selected_id)

    def _replace_review_clip(self, index: int, clip: dict[str, object]) -> None:
        if not (0 <= index < len(self.clips)):
            return
        self.clips[index] = clip
        self.clip_list.delete(index)
        self.clip_list.insert(index, format_clip_summary(clip))
        self.clip_list.selection_clear(0, END)
        self.clip_list.selection_set(index)
        self.clip_list.see(index)
        self.show_selected_clip()

    def _build_preview_cards(self) -> None:
        self._destroy_preview_cards()
        if self.selected_video is None:
            return
        for index, clip in enumerate(self.clips):
            selected_var = tk.BooleanVar(value=True)
            selected_var.set(bool(clip.get("export_selected", True)) and not bool(clip.get("rejected", False)))
            self.clip_selection_vars.append(selected_var)
            card = ClipPreviewCard(
                self.preview_frame,
                video_path=self.selected_video,
                clip=clip,
                selected_var=selected_var,
                on_focus=lambda i=index: self._select_clip_index(i),
                on_review_change=lambda updated_clip, i=index: self._replace_review_clip(i, updated_clip),
                stop_others=lambda active=None: self._stop_preview_cards(active),
                request_audio_preview=self._request_audio_preview,
                request_video_preview=self._request_video_preview if self.vlc_preview_enabled else None,
            )
            self._install_glass_surface(card.frame, opacity=0.20, blur_radius=24)
            row, column = grid_position(index, columns=2)
            card.frame.grid(row=row, column=column, sticky="nsew", padx=8, pady=8)
            bind_mousewheel_tree(card.frame, self._scroll_preview_grid)
            self.preview_frame.grid_columnconfigure(column, weight=1)
            self.preview_cards.append(card)

    def _destroy_preview_cards(self) -> None:
        self.pending_audio_cards.clear()
        self.pending_video_cards.clear()
        for card in self.preview_cards:
            card.destroy()
        self.preview_cards = []
        self.clip_selection_vars = []

    def _request_audio_preview(self, card: "ClipPreviewCard") -> None:
        if self.selected_video is None:
            return
        self.pending_audio_cards.add(card)
        self.audio_preview_queue.submit(
            card,
            self.selected_video,
            card.clip,
            Path.cwd() / "outputs" / "preview_audio",
        )
        self._ensure_audio_polling()

    def _request_video_preview(self, card: "ClipPreviewCard") -> None:
        if self.selected_video is None:
            return
        self.pending_video_cards.add(card)
        self.video_preview_queue.submit(
            card,
            self.selected_video,
            card.clip,
            Path.cwd() / "outputs" / "preview_video",
        )
        self._ensure_video_polling()

    def _ensure_audio_polling(self) -> None:
        if self.audio_poll_after_id is not None:
            return
        self.audio_poll_after_id = self.root.after(150, self._poll_audio_preview_results)

    def _poll_audio_preview_results(self) -> None:
        self.audio_poll_after_id = None
        for result in self.audio_preview_queue.drain_results():
            card = result.target
            self.pending_audio_cards.discard(card)
            if not isinstance(card, ClipPreviewCard) or card.destroyed:
                continue
            if result.audio_path is not None:
                card.set_audio_ready(result.audio_path)
            else:
                card.set_audio_failed()
        if self.pending_audio_cards:
            self._ensure_audio_polling()

    def _ensure_video_polling(self) -> None:
        if self.video_poll_after_id is not None:
            return
        self.video_poll_after_id = self.root.after(200, self._poll_video_preview_results)

    def _poll_video_preview_results(self) -> None:
        self.video_poll_after_id = None
        for result in self.video_preview_queue.drain_results():
            card = result.target
            self.pending_video_cards.discard(card)
            if not isinstance(card, ClipPreviewCard) or card.destroyed:
                continue
            if result.video_path is not None:
                card.set_video_ready(result.video_path)
            else:
                card.set_video_failed()
        if self.pending_video_cards:
            self._ensure_video_polling()

    def _select_clip_index(self, index: int) -> None:
        self.clip_list.selection_clear(0, END)
        self.clip_list.selection_set(index)
        self.clip_list.see(index)
        self.show_selected_clip()

    def _update_preview_scroll_region(self, _event=None) -> None:
        self.preview_canvas.configure(scrollregion=self.preview_canvas.bbox("all"))

    def _update_preview_width(self, event) -> None:
        self.preview_canvas.itemconfigure(self.preview_window, width=event.width)

    def _scroll_preview_grid(self, event) -> None:
        units = mousewheel_scroll_units(event)
        if units:
            self.preview_canvas.yview_scroll(units, "units")
        return "break"

    def _stop_preview_cards(self, active=None) -> None:
        for card in self.preview_cards:
            if card is not active:
                card.stop_playback()

    def _open_resolve_worker(self, script_path: Path) -> None:
        try:
            result = run_resolve_handoff(script_path)
            if result.ok:
                self.root.after(0, lambda: self._open_resolve_done(result.message))
            else:
                raise RuntimeError(result.message)
        except Exception as exc:
            error_text = format_error_message(exc)
            log_path = self._write_error_log(exc)
            self.root.after(0, lambda: self._open_resolve_failed(error_text, log_path))

    def _open_resolve_done(self, message: str) -> None:
        self.status_var.set("Resolve handoff complete.")
        self._hide_busy_strip()
        self._set_busy(False)
        self.save_button.configure(state="normal")
        self.export_clips_button.configure(state="normal")
        self.export_audio_button.configure(state="normal")
        self.open_resolve_button.configure(state="normal")
        messagebox.showinfo("OpenClip", message)

    def _open_resolve_failed(self, error_text: str, log_path: Path) -> None:
        self.status_var.set("Resolve handoff failed.")
        self._hide_busy_strip()
        self._set_busy(False)
        if self.analysis_path is not None:
            self.save_button.configure(state="normal")
            self.export_clips_button.configure(state="normal")
            self.export_audio_button.configure(state="normal")
        self.open_resolve_button.configure(state="normal")
        messagebox.showerror("OpenClip", f"{error_text}\n\nLog: {log_path}")

    def reset_app(self) -> None:
        self._stop_preview_cards()
        try:
            pygame.mixer.music.stop()
        except pygame.error:
            pass
        self._hide_busy_strip()

        initial_state = initial_ui_state_values()
        self.selected_video = None
        self.force_cpu_analysis = False
        self.status_var.set(initial_state["status"])
        self.workflow_var.set(initial_state["workflow"])
        self.file_var.set(initial_state["file"])
        self.url_var.set(initial_state["url"])
        self.model_var.set(initial_state["model"])
        self.acceleration_var.set(initial_state["acceleration"])
        self.max_clip_var.set(initial_state["max_clip"])
        self.sort_var.set(initial_state["sort"])

        self._clear_results()
        self._set_busy(False)
        self.save_button.configure(state="disabled")
        self.export_clips_button.configure(state="disabled")
        self.export_audio_button.configure(state="disabled")
        self.open_resolve_button.configure(state="disabled")

    def _clear_results(self) -> None:
        self.clip_list.delete(0, END)
        self._destroy_preview_cards()
        self.clips = []
        self.analysis_path = None
        self.resolve_script_path = None
        self.analysis_payload = None
        self.detail_text.configure(state="normal")
        self.detail_text.delete("1.0", END)
        self.detail_text.insert("1.0", DETAIL_PLACEHOLDER)
        self.detail_text.configure(state="disabled")

    def _set_busy(self, busy: bool) -> None:
        state = "disabled" if busy else "normal"
        self.upload_button.configure(state=state)
        self.url_entry.configure(state=state)
        self.import_url_button.configure(state=state)
        self.start_button.configure(state=state)
        self.reset_button.configure(state=state)
        if busy:
            self.save_button.configure(state="disabled")
            self.export_clips_button.configure(state="disabled")
            self.export_audio_button.configure(state="disabled")
            self.open_resolve_button.configure(state="disabled")

    def _write_error_log(self, exc: BaseException) -> Path:
        output_dir = Path.cwd() / "outputs"
        output_dir.mkdir(parents=True, exist_ok=True)
        log_path = output_dir / "openclip-last-error.log"
        log_path.write_text(
            "".join(traceback.format_exception(type(exc), exc, exc.__traceback__)),
            encoding="utf-8",
        )
        return log_path


class ClipPreviewCard:
    PREVIEW_START_WIDTH = 440

    def __init__(
        self,
        parent: tk.Widget,
        video_path: Path,
        clip: dict[str, object],
        selected_var: tk.BooleanVar,
        on_focus,
        on_review_change,
        stop_others,
        request_audio_preview,
        request_video_preview,
    ) -> None:
        self.clip = clip
        self.selected_var = selected_var
        self.on_focus = on_focus
        self.on_review_change = on_review_change
        self.stop_others = stop_others
        self.request_audio_preview = request_audio_preview
        self.request_video_preview = request_video_preview
        self.reader = VideoFrameReader(video_path)
        self.source_duration = self.reader.duration_seconds
        self.playing = False
        self.destroyed = False
        self.updating_slider = False
        self.play_started_at = 0.0
        self.play_start_offset = 0.0
        self.photo = None
        self.duration = clip_duration(clip)
        self.audio_path: Path | None = None
        self.vlc_player: EmbeddedVlcClipPlayer | None = None
        self.vlc_surface_visible = False
        self.preview_size = preview_size_for_width(self.PREVIEW_START_WIDTH)
        self.resize_after_id: str | None = None
        self.title_var = tk.StringVar(value=str(clip.get("title", "")))
        self.start_var = tk.StringVar(value=f"{float(clip.get('start', 0)):.2f}")
        self.end_var = tk.StringVar(value=f"{float(clip.get('end', 0)):.2f}")

        self.frame = tk.Frame(parent, bg=COLORS["glass"], padx=10, pady=10, highlightthickness=1)
        self.frame.configure(highlightbackground=COLORS["line"], highlightcolor=COLORS["line_hot"])

        self.title_label = tk.Label(
            self.frame,
            text=self._review_header_text(),
            bg=COLORS["glass"],
            fg=COLORS["text"],
            font=("Segoe UI", 10, "bold"),
            anchor="w",
        )
        self.title_label.pack(anchor="w")

        edit_row = tk.Frame(self.frame, bg=COLORS["glass"])
        edit_row.pack(anchor="w", pady=(7, 0))
        title_entry = tk.Entry(
            edit_row,
            textvariable=self.title_var,
            width=38,
            bg=COLORS["field"],
            fg=COLORS["text"],
            insertbackground=COLORS["text"],
            relief="flat",
            font=("Segoe UI", 9),
        )
        title_entry.pack(side=LEFT)

        trim_row = tk.Frame(self.frame, bg=COLORS["glass"])
        trim_row.pack(anchor="w", pady=(5, 0))
        for label_text, variable in (("Start", self.start_var), ("End", self.end_var)):
            label = tk.Label(
                trim_row,
                text=label_text,
                bg=COLORS["glass"],
                fg=COLORS["muted"],
                font=("Segoe UI", 8),
            )
            label.pack(side=LEFT, padx=(0, 4))
            entry = tk.Entry(
                trim_row,
                textvariable=variable,
                width=7,
                bg=COLORS["field"],
                fg=COLORS["text"],
                insertbackground=COLORS["text"],
                relief="flat",
                font=("Segoe UI", 8),
            )
            entry.pack(side=LEFT, padx=(0, 8))
        apply_button = tk.Button(
            trim_row,
            text="Apply",
            command=self.apply_edits,
            bg=COLORS["glass_soft"],
            fg=COLORS["text"],
            activebackground=COLORS["glass_lift"],
            activeforeground=COLORS["text"],
            bd=0,
            padx=8,
            pady=2,
            font=("Segoe UI", 8, "bold"),
        )
        apply_button.pack(side=LEFT)

        review_row = tk.Frame(self.frame, bg=COLORS["glass"])
        review_row.pack(anchor="w", pady=(5, 0))
        self.favorite_button = tk.Button(
            review_row,
            text="Favorite",
            command=self.toggle_favorite,
            bg=COLORS["glass_soft"],
            fg=COLORS["text"],
            activebackground=COLORS["glass_lift"],
            activeforeground=COLORS["text"],
            bd=0,
            padx=8,
            pady=2,
            font=("Segoe UI", 8, "bold"),
        )
        self.favorite_button.pack(side=LEFT)
        self.reject_button = tk.Button(
            review_row,
            text="Reject",
            command=self.toggle_rejected,
            bg=COLORS["glass_soft"],
            fg=COLORS["text"],
            activebackground=COLORS["glass_lift"],
            activeforeground=COLORS["text"],
            bd=0,
            padx=8,
            pady=2,
            font=("Segoe UI", 8, "bold"),
        )
        self.reject_button.pack(side=LEFT, padx=(6, 0))

        self.video_container = tk.Frame(
            self.frame,
            width=self.preview_size[0],
            height=self.preview_size[1],
            bg="#050b12",
            highlightthickness=0,
        )
        self.video_container.pack(fill=X, pady=(7, 6))
        self.video_container.pack_propagate(False)
        self.video_container.bind("<Button-1>", lambda _event: self.on_focus())

        self.canvas = tk.Canvas(
            self.video_container,
            width=self.preview_size[0],
            height=self.preview_size[1],
            bg="#050b12",
            highlightthickness=0,
            cursor="hand2",
        )
        self.canvas.pack(fill=BOTH, expand=True)
        self.canvas.bind("<Button-1>", lambda _event: self.on_focus())

        self.vlc_host = tk.Frame(self.video_container, bg="#050b12", highlightthickness=0)
        self.vlc_host.bind("<Button-1>", lambda _event: self.on_focus())

        self.slider = tk.Scale(
            self.frame,
            from_=0,
            to=max(1, self.duration),
            orient="horizontal",
            showvalue=False,
            resolution=0.25,
            bg=COLORS["glass"],
            fg=COLORS["text"],
            troughcolor=COLORS["field"],
            highlightthickness=0,
            command=self._scrub,
        )
        self.slider.pack(fill=X)

        row = tk.Frame(self.frame, bg=COLORS["glass"])
        row.pack(anchor="w", pady=(4, 0))
        self.play_button = tk.Button(
            row,
            text="Play",
            command=self.toggle_playback,
            bg=COLORS["cyan"],
            fg=COLORS["button_text"],
            activebackground=COLORS["button_active"],
            activeforeground=COLORS["button_text"],
            bd=0,
            padx=10,
            pady=4,
            font=("Segoe UI", 9, "bold"),
        )
        self.play_button.pack(side=LEFT)
        self.time_label = tk.Label(
            row,
            text="0.0s",
            bg=COLORS["glass"],
            fg=COLORS["muted"],
            font=("Segoe UI", 9),
        )
        self.time_label.pack(side=LEFT, padx=(8, 0))
        self.audio_label = tk.Label(
            row,
            text="audio...",
            bg=COLORS["glass"],
            fg=COLORS["muted"],
            font=("Segoe UI", 9),
        )
        self.audio_label.pack(side=LEFT, padx=(12, 0))

        check = tk.Checkbutton(
            self.frame,
            text="Send to Resolve",
            variable=self.selected_var,
            command=self.set_export_selected,
            bg=COLORS["glass"],
            fg=COLORS["text"],
            selectcolor=COLORS["field"],
            activebackground=COLORS["glass"],
            activeforeground=COLORS["text"],
            font=("Segoe UI", 9),
        )
        check.pack(anchor="w", pady=(5, 0))

        self.show_frame_at(0)
        self.refresh_review_controls()
        self.frame.bind("<Configure>", self._queue_resize_preview)
        self.request_audio_preview(self)
        if self.request_video_preview is not None:
            self.audio_label.configure(text="video...", fg=COLORS["line_hot"])
            self.request_video_preview(self)

    def _review_header_text(self) -> str:
        flags = []
        if self.clip.get("favorite"):
            flags.append("Favorite")
        if self.clip.get("rejected"):
            flags.append("Rejected")
        elif not self.clip.get("export_selected", True):
            flags.append("Skipped")
        suffix = f"  {' / '.join(flags)}" if flags else ""
        return f"#{self.clip.get('rank')}  Score {self.clip.get('score')}{suffix}"

    def refresh_review_controls(self) -> None:
        rejected = bool(self.clip.get("rejected", False))
        self.title_label.configure(
            text=self._review_header_text(),
            fg=COLORS["danger"] if rejected else COLORS["text"],
        )
        self.favorite_button.configure(text="Unfavorite" if self.clip.get("favorite") else "Favorite")
        self.reject_button.configure(text="Restore" if rejected else "Reject")
        self.selected_var.set(bool(self.clip.get("export_selected", True)) and not rejected)

    def _set_clip(self, clip: dict[str, object], update_fields: bool = False) -> None:
        self.clip = clip
        self.duration = clip_duration(clip)
        self.slider.configure(to=max(1, self.duration))
        if update_fields:
            self.title_var.set(str(clip.get("title", "")))
            self.start_var.set(f"{float(clip.get('start', 0)):.2f}")
            self.end_var.set(f"{float(clip.get('end', 0)):.2f}")
        self.refresh_review_controls()
        self.show_frame_at(min(float(self.slider.get()), self.duration))
        self.on_review_change(self.clip)

    def apply_edits(self) -> None:
        try:
            start = float(self.start_var.get())
            end = float(self.end_var.get())
            updated = apply_review_title(self.clip, self.title_var.get())
            updated = apply_review_bounds(
                updated,
                start=start,
                end=end,
                source_duration=self.source_duration or None,
            )
        except ValueError as exc:
            messagebox.showerror("OpenClip", format_error_message(exc))
            return
        self._set_clip(updated, update_fields=True)

    def toggle_favorite(self) -> None:
        self._set_clip(toggle_review_favorite(self.clip))

    def toggle_rejected(self) -> None:
        rejected = not bool(self.clip.get("rejected", False))
        updated = reject_review_clip(self.clip, rejected=rejected)
        if not rejected:
            updated["export_selected"] = True
        self._set_clip(updated, update_fields=True)

    def set_export_selected(self) -> None:
        updated = dict(self.clip)
        selected = bool(self.selected_var.get())
        updated["export_selected"] = selected
        if selected and updated.get("rejected"):
            updated = reject_review_clip(updated, rejected=False)
            updated["export_selected"] = True
        self._set_clip(updated)

    def _queue_resize_preview(self, _event=None) -> None:
        if self.resize_after_id is not None:
            self.frame.after_cancel(self.resize_after_id)
        self.resize_after_id = self.frame.after(80, self._resize_preview)

    def _resize_preview(self) -> None:
        self.resize_after_id = None
        width = max(1, self.frame.winfo_width() - 20)
        next_size = preview_size_for_width(width)
        if next_size == self.preview_size:
            return
        self.preview_size = next_size
        self.video_container.configure(width=next_size[0], height=next_size[1])
        self.canvas.configure(width=next_size[0], height=next_size[1])
        self.vlc_host.configure(width=next_size[0], height=next_size[1])
        if not self.vlc_surface_visible:
            self.show_frame_at(float(self.slider.get()))

    def toggle_playback(self) -> None:
        if not self.playing:
            self.stop_others(self)
            self.playing = True
            self.play_started_at = time.monotonic()
            self.play_start_offset = float(self.slider.get())
            if self.vlc_player is not None:
                self._show_vlc_surface()
                self.vlc_player.play_from(self.play_start_offset)
            else:
                self._start_audio()
        else:
            self.playing = False
            if self.vlc_player is not None and self.vlc_surface_visible:
                self.vlc_player.pause()
            else:
                pygame.mixer.music.stop()
        self.play_button.configure(text="Pause" if self.playing else "Play")
        if self.playing:
            self._tick()

    def stop_playback(self) -> None:
        self.playing = False
        self.play_button.configure(text="Play")
        if self.vlc_player is not None:
            self.vlc_player.stop()
            self._show_canvas_surface()
            self.show_frame_at(float(self.slider.get()))
        else:
            pygame.mixer.music.stop()

    def _tick(self) -> None:
        if not self.playing:
            return
        vlc_local_seconds = (
            self.vlc_player.local_seconds()
            if self.vlc_player is not None and self.vlc_surface_visible
            else None
        )
        next_value = (
            vlc_local_seconds
            if vlc_local_seconds is not None
            else self.play_start_offset + (time.monotonic() - self.play_started_at)
        )
        if next_value >= self.duration:
            next_value = self.duration
            self.playing = False
            self.play_button.configure(text="Play")
            if self.vlc_player is not None and self.vlc_surface_visible:
                self.vlc_player.stop()
                self._show_canvas_surface()
            else:
                pygame.mixer.music.stop()
        self.updating_slider = True
        self.slider.set(next_value)
        self.updating_slider = False
        if self.vlc_player is not None and self.vlc_surface_visible:
            self.time_label.configure(text=f"{next_value:.1f}s / {self.duration:.1f}s")
        else:
            self.show_playback_frame_at(next_value)
        self.frame.after(50 if self.vlc_surface_visible else 100, self._tick)

    def _scrub(self, value: str) -> None:
        if self.updating_slider:
            return
        local_seconds = float(value)
        if self.vlc_player is not None and self.vlc_surface_visible:
            self.vlc_player.seek(local_seconds)
            self.play_started_at = time.monotonic()
            self.play_start_offset = local_seconds
            self.time_label.configure(text=f"{local_seconds:.1f}s / {self.duration:.1f}s")
            return
        self.show_frame_at(local_seconds)

    def show_frame_at(self, local_seconds: float) -> None:
        if self.vlc_player is not None and self.vlc_surface_visible:
            self.vlc_player.seek(local_seconds)
            self.time_label.configure(text=f"{local_seconds:.1f}s / {self.duration:.1f}s")
            return
        source_seconds = slider_to_seconds(self.clip, local_seconds)
        image = self.reader.read_frame(source_seconds, self.preview_size)
        self._paint_frame(image)
        self.time_label.configure(text=f"{local_seconds:.1f}s / {self.duration:.1f}s")

    def show_playback_frame_at(self, local_seconds: float) -> None:
        if self.vlc_player is not None and self.vlc_surface_visible:
            self.time_label.configure(text=f"{local_seconds:.1f}s / {self.duration:.1f}s")
            return
        source_seconds = slider_to_seconds(self.clip, local_seconds)
        image = self.reader.read_frame_near(source_seconds, self.preview_size)
        self._paint_frame(image)
        self.time_label.configure(text=f"{local_seconds:.1f}s / {self.duration:.1f}s")

    def _paint_frame(self, image) -> None:
        if image is not None:
            self.photo = image
            self.canvas.delete("all")
            self.canvas.create_image(0, 0, image=self.photo, anchor="nw")

    def _show_vlc_surface(self) -> None:
        if self.vlc_player is None or self.vlc_surface_visible:
            return
        self.canvas.pack_forget()
        self.vlc_host.pack(fill=BOTH, expand=True)
        self.vlc_surface_visible = True

    def _show_canvas_surface(self) -> None:
        if not self.vlc_surface_visible:
            return
        self.vlc_host.pack_forget()
        self.canvas.pack(fill=BOTH, expand=True)
        self.vlc_surface_visible = False

    def set_audio_ready(self, audio_path: Path) -> None:
        if self.destroyed:
            return
        self.audio_path = audio_path
        self.audio_label.configure(text="audio", fg=COLORS["line_hot"])

    def set_audio_failed(self) -> None:
        if self.destroyed:
            return
        self.audio_path = None
        self.audio_label.configure(text="no audio", fg=COLORS["danger"])

    def set_video_ready(self, video_path: Path) -> None:
        if self.destroyed:
            return
        try:
            playback_clip = {"start": 0.0, "end": self.duration}
            if self.vlc_player is not None:
                self.vlc_player.close()
            self.vlc_player = EmbeddedVlcClipPlayer(self.vlc_host, video_path, playback_clip)
            self.audio_label.configure(text="vlc", fg=COLORS["line_hot"])
        except Exception:
            self.set_video_failed()

    def set_video_failed(self) -> None:
        if self.destroyed:
            return
        self.vlc_player = None
        self.audio_label.configure(text="audio" if self.audio_path is not None else "no vlc", fg=COLORS["line_hot"])

    def _start_audio(self) -> None:
        if self.audio_path is None:
            return
        try:
            pygame.mixer.music.load(str(self.audio_path))
            pygame.mixer.music.play(start=float(self.slider.get()))
        except Exception:
            pygame.mixer.music.play()

    def destroy(self) -> None:
        self.destroyed = True
        self.playing = False
        if self.resize_after_id is not None:
            self.frame.after_cancel(self.resize_after_id)
            self.resize_after_id = None
        pygame.mixer.music.stop()
        if self.vlc_player is not None:
            self.vlc_player.close()
        self.reader.close()
        self.frame.destroy()


def main() -> int:
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    root = tk.Tk()
    OpenClipApp(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
