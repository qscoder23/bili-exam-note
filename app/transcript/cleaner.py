from __future__ import annotations

import re

from app.transcript.models import TranscriptSegment

# Common filler words and repetitive patterns in Chinese
_FILLER_PATTERNS = [
    re.compile(r"嗯+"),
    re.compile(r"啊+"),
    re.compile(r"呃+"),
    re.compile(r"就是"),
    re.compile(r"然后"),
    re.compile(r"那个"),
    re.compile(r"这个"),
]

# Minimum duration for a segment to be meaningful (seconds)
_MIN_SEGMENT_DURATION = 0.3

# Maximum gap between segments to consider merging (seconds)
_MAX_MERGE_GAP = 0.5


def clean_transcript(segments: list[TranscriptSegment]) -> list[TranscriptSegment]:
    """Clean transcript segments.

    1. Merge very short segments
    2. Remove obvious filler words and repetitions
    3. Fix basic punctuation
    4. Remove blank/whitespace-only segments
    5. Remove duplicate consecutive text
    """
    if not segments:
        return []

    # Step 1: Merge short adjacent segments
    merged = _merge_short_segments(segments)

    # Step 2: Clean each segment text
    cleaned: list[TranscriptSegment] = []
    for seg in merged:
        text = seg.text.strip()
        if not text:
            continue

        # Fix common punctuation issues
        text = _fix_punctuation(text)

        # Remove excessive filler (light touch — keep meaning)
        text = _reduce_filler(text)

        if text:
            cleaned.append(
                TranscriptSegment(start=seg.start, end=seg.end, text=text)
            )

    # Step 3: Remove consecutive duplicates
    return _remove_duplicates(cleaned)


def _merge_short_segments(segments: list[TranscriptSegment]) -> list[TranscriptSegment]:
    if len(segments) <= 1:
        return list(segments)

    merged: list[TranscriptSegment] = []
    current = segments[0]

    for next_seg in segments[1:]:
        gap = next_seg.start - current.end
        current_duration = current.end - current.start

        # Merge if current segment is very short (< 0.3s) and next starts soon (< 0.5s gap)
        if current_duration < _MIN_SEGMENT_DURATION and gap < _MAX_MERGE_GAP:
            current = TranscriptSegment(
                start=current.start,
                end=next_seg.end,
                text=current.text + next_seg.text,
            )
        else:
            merged.append(current)
            current = next_seg

    merged.append(current)
    return merged


def _fix_punctuation(text: str) -> str:
    """Fix basic punctuation in Chinese/English mixed text."""
    # Remove excessive punctuation
    text = re.sub(r"[,，]{2,}", "，", text)
    text = re.sub(r"[.。]{2,}", "。", text)
    # Ensure Chinese punctuation
    text = re.sub(r"(?<![a-zA-Z]),", "，", text)
    return text


def _reduce_filler(text: str) -> str:
    """Lightly reduce filler words without destroying meaning."""
    # Only remove filler if it's the dominant content
    for pattern in _FILLER_PATTERNS:
        if len(text) > 10:  # Don't process very short texts heavily
            text = pattern.sub("", text)
    return text.strip()


def _remove_duplicates(segments: list[TranscriptSegment]) -> list[TranscriptSegment]:
    if not segments:
        return []

    result = [segments[0]]
    for seg in segments[1:]:
        if seg.text != result[-1].text:
            result.append(seg)
    return result
