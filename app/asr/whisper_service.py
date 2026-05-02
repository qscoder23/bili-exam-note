from __future__ import annotations

import logging
from pathlib import Path

from app.config import settings
from app.errors import AsrFailedError
from app.transcript.models import TranscriptSegment

logger = logging.getLogger(__name__)


def transcribe_audio(audio_path: Path) -> list[TranscriptSegment]:
    """Transcribe audio file using faster-whisper.

    Args:
        audio_path: Path to a 16kHz mono WAV file.

    Returns:
        List of TranscriptSegment with timestamps.
    """
    if not settings.asr_enabled:
        raise AsrFailedError("ASR is disabled in settings (ASR_ENABLED=false)")

    try:
        from faster_whisper import WhisperModel
    except ImportError:
        raise AsrFailedError(
            "faster-whisper not installed. Install with: pip install faster-whisper"
        )

    model_size = settings.asr_model
    device = settings.asr_device if settings.asr_device != "auto" else "cpu"
    compute_type = settings.asr_compute_type if settings.asr_compute_type != "auto" else "int8"

    logger.info(f"Loading whisper model: {model_size} (device={device}, compute={compute_type})")
    model = WhisperModel(model_size, device=device, compute_type=compute_type)

    segments_out, _ = model.transcribe(
        str(audio_path),
        beam_size=5,
        language="zh",
        vad_filter=True,
    )

    segments: list[TranscriptSegment] = []
    for seg in segments_out:
        segments.append(
            TranscriptSegment(
                start=round(seg.start, 2),
                end=round(seg.end, 2),
                text=seg.text.strip(),
            )
        )

    logger.info(f"ASR complete: {len(segments)} segments, {segments[-1].end:.0f}s total")
    return segments


def transcribe_with_fallback(
    bvid: str,
    cid: int,
    subtitle_segments: list[TranscriptSegment] | None = None,
    audio_path: Path | None = None,
) -> list[TranscriptSegment]:
    """Get transcript with ASR fallback.

    Priority:
    1. Use provided subtitle_segments if available
    2. Transcribe from audio_path if available
    3. Download audio and transcribe if neither is available
    """
    if subtitle_segments:
        return subtitle_segments

    if audio_path and audio_path.exists():
        return transcribe_audio(audio_path)

    raise AsrFailedError(
        f"No transcript available for BV{bvid} cid={cid}. "
        "Neither subtitles nor audio were provided."
    )
