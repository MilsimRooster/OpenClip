from __future__ import annotations

LOADING_MESSAGES = (
    "Fixing the discombobulator...",
    "Finding the part where the timeline wakes up...",
    "Negotiating with the waveform...",
    "Polishing the suspiciously good bits...",
    "Sharpening the jump cuts...",
    "Convincing Whisper to pay attention...",
    "Compressing chaos into short-form fuel...",
    "Checking the vibe capacitor...",
)


def loading_message_at(index: int) -> str:
    return LOADING_MESSAGES[index % len(LOADING_MESSAGES)]
