from __future__ import annotations

import argparse
from pathlib import Path

from openclip.analyzer import analyze_transcript_file, analyze_video_file
from openclip.resolve_handoff import write_resolve_handoff_script


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="openclip")
    subparsers = parser.add_subparsers(dest="command", required=True)

    analyze = subparsers.add_parser("analyze-transcript")
    analyze.add_argument("transcript", type=Path)
    analyze.add_argument("-o", "--output", type=Path, required=True)
    analyze.add_argument("--top", type=int, default=10)
    analyze.add_argument("--min-seconds", type=float, default=20)
    analyze.add_argument("--max-seconds", type=float, default=90)

    handoff = subparsers.add_parser("resolve-handoff")
    handoff.add_argument("analysis", type=Path)
    handoff.add_argument("-o", "--output", type=Path, required=True)
    handoff.add_argument("--frame-rate", type=float, default=30)

    analyze_mp4 = subparsers.add_parser("analyze-mp4")
    analyze_mp4.add_argument("video", type=Path)
    analyze_mp4.add_argument("-o", "--output", type=Path, required=True)
    analyze_mp4.add_argument("--transcript-output", type=Path)
    analyze_mp4.add_argument("--top", type=int, default=10)
    analyze_mp4.add_argument("--min-seconds", type=float, default=20)
    analyze_mp4.add_argument("--max-seconds", type=float, default=90)
    analyze_mp4.add_argument("--model", default="base")
    analyze_mp4.add_argument("--device", default="cpu")
    analyze_mp4.add_argument("--compute-type", default="int8")
    analyze_mp4.add_argument("--transcriber", choices=["faster-whisper", "missing"], default="faster-whisper")

    args = parser.parse_args(argv)

    if args.command == "analyze-transcript":
        result = analyze_transcript_file(
            args.transcript,
            args.output,
            top=args.top,
            min_seconds=args.min_seconds,
            max_seconds=args.max_seconds,
        )
        print(f"Wrote {len(result.clips)} clips to {args.output}")
        return 0

    if args.command == "resolve-handoff":
        output = write_resolve_handoff_script(args.analysis, args.output, frame_rate=args.frame_rate)
        print(f"Wrote Resolve handoff script to {output}")
        return 0

    if args.command == "analyze-mp4":
        if args.transcriber != "faster-whisper":
            parser.exit(2, f"Unknown transcriber: {args.transcriber}\n")
        result = analyze_video_file(
            args.video,
            args.output,
            transcript_output_path=args.transcript_output,
            top=args.top,
            min_seconds=args.min_seconds,
            max_seconds=args.max_seconds,
            model_name=args.model,
            device=args.device,
            compute_type=args.compute_type,
        )
        print(f"Wrote {len(result.clips)} clips to {args.output}")
        return 0

    return 1
