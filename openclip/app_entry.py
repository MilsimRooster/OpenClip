from __future__ import annotations

import runpy
import sys
import traceback
from pathlib import Path

HANDOFF_RUN_FLAG = "--openclip-run-resolve-script"


def _report_runner_error(message: str, script_path: Path | None = None) -> None:
    text = message if message.endswith("\n") else message + "\n"
    stderr = getattr(sys, "stderr", None)
    if stderr is not None and hasattr(stderr, "write"):
        stderr.write(text)
        stderr.flush()
        return

    log_path = (
        script_path.with_suffix(".openclip-runner-error.log")
        if script_path is not None
        else Path.cwd() / "openclip-runner-error.log"
    )
    try:
        log_path.write_text(text, encoding="utf-8")
    except Exception:
        pass


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] == HANDOFF_RUN_FLAG:
        if len(args) < 2:
            _report_runner_error("Missing Resolve handoff script path.")
            return 2
        script_path = Path(args[1])
        try:
            runpy.run_path(str(script_path), run_name="__main__")
            return 0
        except Exception as exc:
            details = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
            _report_runner_error(
                f"OpenClip Resolve handoff failed: {exc}\n{details}",
                script_path,
            )
            return 1

    from openclip.gui import main as gui_main

    return gui_main()
