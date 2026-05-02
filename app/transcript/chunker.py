from __future__ import annotations

from app.transcript.models import TranscriptSegment, TranscriptChunk

DEFAULT_MIN_CHARS = 1500
DEFAULT_MAX_CHARS = 3000


def chunk_transcript(
    segments: list[TranscriptSegment],
    min_chars: int = DEFAULT_MIN_CHARS,
    max_chars: int = DEFAULT_MAX_CHARS,
) -> list[TranscriptChunk]:
    """Split transcript segments into ~1500-3000 character chunks.

    Tries not to cut in the middle of a topic.
    """
    if not segments:
        return []

    chunks: list[TranscriptChunk] = []
    current_segs: list[TranscriptSegment] = []
    current_len = 0
    chunk_index = 0

    for seg in segments:
        seg_len = len(seg.text)

        if current_len + seg_len > max_chars and current_len >= min_chars:
            # Flush current chunk
            chunks.append(_make_chunk(chunk_index, current_segs))
            chunk_index += 1
            current_segs = []
            current_len = 0

        current_segs.append(seg)
        current_len += seg_len

    # Flush remaining
    if current_segs:
        chunks.append(_make_chunk(chunk_index, current_segs))

    return chunks


def _make_chunk(index: int, segments: list[TranscriptSegment]) -> TranscriptChunk:
    start = segments[0].start
    end = segments[-1].end
    text = " ".join(seg.text for seg in segments)
    return TranscriptChunk(index=index, start=start, end=end, text=text)
