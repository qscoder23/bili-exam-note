from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from app.db.database import get_connection
from app.transcript.models import TranscriptSegment

logger = logging.getLogger(__name__)


def make_video_key(bvid: str, cid: int | None = None, page: int | None = None, order: int | None = None) -> str:
    """Generate a unique video key."""
    return f"{bvid}_{cid or page or order}"


def save_transcript(
    video_key: str,
    segments: list[TranscriptSegment],
    source: str = "unknown",
) -> None:
    conn = get_connection()
    segments_json = json.dumps(
        [s.model_dump() for s in segments], ensure_ascii=False
    )
    full_text = "\n".join(s.text for s in segments)
    now = datetime.now(timezone.utc).isoformat()

    conn.execute(
        """INSERT OR REPLACE INTO transcripts (video_key, source, text, segments_json, created_at)
           VALUES (?, ?, ?, ?, ?)""",
        (video_key, source, full_text, segments_json, now),
    )
    conn.commit()
    conn.close()


def get_transcript(video_key: str) -> list[TranscriptSegment] | None:
    conn = get_connection()
    row = conn.execute(
        "SELECT segments_json FROM transcripts WHERE video_key = ?",
        (video_key,),
    ).fetchone()
    conn.close()

    if not row:
        return None

    data = json.loads(row["segments_json"])
    return [TranscriptSegment(**item) for item in data]


def transcript_exists(video_key: str) -> bool:
    conn = get_connection()
    row = conn.execute(
        "SELECT 1 FROM transcripts WHERE video_key = ?", (video_key,)
    ).fetchone()
    conn.close()
    return row is not None
