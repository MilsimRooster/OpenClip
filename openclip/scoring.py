from __future__ import annotations

import re

from openclip.models import ClipCandidate, ScoredClip, TranscriptSegment

ACTION_WORDS = {
    "do",
    "first",
    "then",
    "step",
    "steps",
    "try",
    "use",
    "fix",
    "check",
    "write",
    "make",
    "stop",
    "start",
    "avoid",
    "replace",
    "instead",
    "should",
    "need",
    "want",
}

HOOK_WORDS = {
    "stop",
    "don't",
    "mistake",
    "wrong",
    "secret",
    "simple",
    "fast",
    "cleaner",
    "better",
    "instead",
    "before",
    "after",
}

REACTION_WORDS = {"wow", "whoa", "laugh", "laughing", "reaction", "surprise", "crazy", "insane"}
ENDING_WORDS = {"finally", "last", "ending", "end", "finish", "finished", "wrap", "recap"}
TRANSITION_WORDS = {"now", "next", "then", "switch", "transition", "meanwhile", "after", "before"}
SCENE_WORDS = {"next", "switch", "transition", "meanwhile", "scene", "cut"}
VISUAL_WORDS = {"look", "see", "watch", "show", "visible", "screen", "camera", "view"}
AUDIO_WORDS = {"hear", "sound", "audio", "loud", "boom", "bang", "music", "noise"}
MOTION_WORDS = {"run", "running", "jump", "turn", "spin", "push", "pull", "sprint", "chase"}


def build_candidates(
    segments: list[TranscriptSegment],
    min_seconds: float = 20,
    max_seconds: float = 90,
) -> list[ClipCandidate]:
    ordered = sorted(segments, key=lambda segment: segment.start)
    candidates: list[ClipCandidate] = []
    start_index = 0

    while start_index < len(ordered):
        window: list[TranscriptSegment] = []
        for segment in ordered[start_index:]:
            if window and segment.end - window[0].start > max_seconds:
                break
            window.append(segment)
        if window and window[-1].end - window[0].start >= min_seconds:
            candidates.append(_candidate_from_segments(window, max_seconds=max_seconds))
        start_index += max(1, len(window))

    return candidates


def score_candidate(candidate: ClipCandidate, rank: int = 0) -> ScoredClip:
    text = _normalize_text(candidate.text)
    words = set(re.findall(r"[a-z']+", text))
    first_sentence = text.split(".", 1)[0]

    action_hits = sorted(words & ACTION_WORDS)
    hook_hits = sorted(set(re.findall(r"[a-z']+", first_sentence)) & HOOK_WORDS)
    detection_source = _detect_source(candidate, words, action_hits)
    content_type = _content_type(words, hook_hits)
    score = 35
    reasons: list[str] = []

    if action_hits:
        score += min(35, len(action_hits) * 7)
        reasons.append("Actionable language")
    if hook_hits:
        score += min(20, len(hook_hits) * 10)
        reasons.append("strong hook")
    if 25 <= candidate.duration <= 75:
        score += 10
        reasons.append("shorts-friendly length")
    if _looks_self_contained(text):
        score += 10
        reasons.append("self-contained thought")
    if detection_source != "Speech Activity":
        score += 8
        reasons.append(detection_source)
    if content_type == "Hook":
        score += 5
    elif content_type in {"Reaction", "Ending"}:
        score += 3

    clip_type = "actionable_advice" if action_hits else "general_moment"
    title = _title_from_text(candidate.text)
    final_score = min(100, score)
    reason = ", ".join(reasons) if reasons else f"{content_type} moment with {detection_source.lower()}"

    return ScoredClip(
        rank=rank,
        clip_id=_clip_id(candidate.start, candidate.end),
        title=title,
        start=candidate.start,
        end=candidate.end,
        duration=candidate.duration,
        score=final_score,
        confidence=final_score,
        detection_source=detection_source,
        content_type=content_type,
        clip_type=clip_type,
        reason=reason,
        transcript=candidate.text,
    )


def rank_candidates(candidates: list[ClipCandidate], top: int) -> list[ScoredClip]:
    scored = [score_candidate(candidate) for candidate in candidates]
    scored.sort(key=lambda clip: (-clip.score, clip.start))
    return [
        ScoredClip(
            rank=index,
            clip_id=clip.clip_id,
            title=clip.title,
            start=clip.start,
            end=clip.end,
            duration=clip.duration,
            score=clip.score,
            confidence=clip.confidence,
            detection_source=clip.detection_source,
            content_type=clip.content_type,
            clip_type=clip.clip_type,
            reason=clip.reason,
            transcript=clip.transcript,
        )
        for index, clip in enumerate(scored[:top], start=1)
    ]


def _candidate_from_segments(segments: list[TranscriptSegment], max_seconds: float | None = None) -> ClipCandidate:
    text = " ".join(segment.text.strip() for segment in segments if segment.text.strip())
    end = segments[-1].end
    if max_seconds is not None:
        end = min(end, segments[0].start + max_seconds)
    return ClipCandidate(
        start=segments[0].start,
        end=end,
        text=text,
        segments=tuple(segments),
    )


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def _looks_self_contained(text: str) -> bool:
    return any(token in text for token in ("first", "then", "because", "if", "when", "instead"))


def _detect_source(candidate: ClipCandidate, words: set[str], action_hits: list[str]) -> str:
    if _has_pause_before_action(candidate, action_hits):
        return "Pause Before Action"
    if words & AUDIO_WORDS:
        return "Audio Peak"
    if words & MOTION_WORDS:
        return "Motion Spike"
    if words & SCENE_WORDS:
        return "Scene Change"
    if words & VISUAL_WORDS:
        return "Visual Distinction"
    return "Speech Activity"


def _has_pause_before_action(candidate: ClipCandidate, action_hits: list[str]) -> bool:
    if not action_hits:
        return False
    segments = candidate.segments
    for previous, current in zip(segments, segments[1:]):
        if current.start - previous.end >= 1.5 and set(re.findall(r"[a-z']+", current.text.lower())) & ACTION_WORDS:
            return True
    return False


def _content_type(words: set[str], hook_hits: list[str]) -> str:
    if hook_hits:
        return "Hook"
    if words & REACTION_WORDS:
        return "Reaction"
    if words & ENDING_WORDS:
        return "Ending"
    if words & TRANSITION_WORDS:
        return "Transition"
    return "Highlight"


def _clip_id(start: float, end: float) -> str:
    return f"clip_{_time_label(start)}_to_{_time_label(end)}"


def _time_label(seconds: float) -> str:
    rounded = max(0, int(round(seconds)))
    minutes = rounded // 60
    remaining_seconds = rounded % 60
    return f"{minutes:02d}-{remaining_seconds:02d}"


def _title_from_text(text: str) -> str:
    words = re.findall(r"[A-Za-z0-9']+", text)
    if not words:
        return "Untitled Clip"
    title_words = words[:7]
    return " ".join(word.capitalize() for word in title_words)
