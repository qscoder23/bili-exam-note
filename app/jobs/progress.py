from __future__ import annotations

import logging
from datetime import datetime, timezone

from app.db.database import get_connection
from app.jobs.models import VideoStatus

logger = logging.getLogger(__name__)


class ProgressTracker:
    """State machine for batch video processing with DB persistence.

    Every video transitions through named states persisted in
    collection_videos.status after each transition. This is the
    source of truth for resume: on restart, query for non-terminal
    states and continue from there.
    """

    def __init__(self, collection_id: int) -> None:
        self._collection_id = collection_id

    def transition(
        self,
        video_id: int,
        new_status: VideoStatus,
        error: str | None = None,
        retry_count: int | None = None,
    ) -> None:
        """Atomically update a video's status and optional error/retry_count.

        On COMPLETE status, also sets completed_at timestamp.
        """
        conn = get_connection()
        now = datetime.now(timezone.utc).isoformat()
        updates: list[str] = ["status = ?", "updated_at = ?"]
        params: list[object] = [new_status.value, now]

        if error is not None:
            updates.append("error = ?")
            params.append(error)
        if retry_count is not None:
            updates.append("retry_count = ?")
            params.append(retry_count)
        if new_status == VideoStatus.COMPLETE:
            updates.append("completed_at = ?")
            params.append(now)
        if new_status == VideoStatus.FAILED:
            updates.append("completed_at = ?")
            params.append(now)

        params.append(video_id)
        conn.execute(
            f"UPDATE collection_videos SET {', '.join(updates)} WHERE id = ?",
            params,
        )
        conn.commit()
        conn.close()

    def set_token_usage(self, video_id: int, token_usage: int) -> None:
        """Set the cumulative token usage for a video."""
        conn = get_connection()
        conn.execute(
            "UPDATE collection_videos SET token_usage = ?, updated_at = ? WHERE id = ?",
            (token_usage, datetime.now(timezone.utc).isoformat(), video_id),
        )
        conn.commit()
        conn.close()

    def get_pending_videos(self) -> list[int]:
        """Return video IDs that need processing.

        Excludes terminal states: COMPLETE and SKIPPED.
        FAILED videos are included — handle_resume() decides their fate.
        """
        conn = get_connection()
        rows = conn.execute(
            """SELECT id FROM collection_videos
               WHERE collection_id = ?
               AND status NOT IN ('complete', 'skipped')
               ORDER BY order_index""",
            (self._collection_id,),
        ).fetchall()
        conn.close()
        return [row["id"] for row in rows]

    def get_failed_videos(self) -> list[dict]:
        """Return all FAILED videos with retry_count and error for resume logic."""
        conn = get_connection()
        rows = conn.execute(
            """SELECT id, order_index, title, retry_count, error
               FROM collection_videos
               WHERE collection_id = ? AND status = 'failed'
               ORDER BY order_index""",
            (self._collection_id,),
        ).fetchall()
        conn.close()
        return [dict(row) for row in rows]

    def handle_resume(self, max_retries: int) -> int:
        """Process FAILED videos for resume. Returns count of auto-skipped videos.

        Rules:
        - retry_count >= max_retries: mark SKIPPED, log warning (per PROG-03)
        - retry_count < max_retries: reset to PENDING, increment retry_count
        """
        failed = self.get_failed_videos()
        skipped_count = 0

        for row in failed:
            vid = row["id"]
            retries = row.get("retry_count", 0)
            if retries >= max_retries:
                self.transition(
                    vid,
                    VideoStatus.SKIPPED,
                    error=f"Max retries ({max_retries}) exceeded after {retries} attempts",
                )
                logger.warning(
                    f"Video {vid} ({row.get('title', 'unknown')}): "
                    f"skipped after {retries} retries (max {max_retries})"
                )
                skipped_count += 1
            else:
                new_retry_count = retries + 1
                self.transition(
                    vid,
                    VideoStatus.PENDING,
                    retry_count=new_retry_count,
                    error=None,
                )
                logger.info(
                    f"Video {vid}: retry {new_retry_count}/{max_retries}"
                )

        return skipped_count

    def get_stats(self) -> dict[str, int]:
        """Return status counts for the collection. Used by ReportGenerator."""
        conn = get_connection()
        rows = conn.execute(
            """SELECT status, COUNT(*) as cnt FROM collection_videos
               WHERE collection_id = ? GROUP BY status""",
            (self._collection_id,),
        ).fetchall()
        conn.close()
        counts: dict[str, int] = {row["status"]: row["cnt"] for row in rows}
        return {
            "complete": counts.get("complete", 0),
            "failed": counts.get("failed", 0),
            "skipped": counts.get("skipped", 0),
            "pending": counts.get("pending", 0),
        }
