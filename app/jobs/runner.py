from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

from app.collection.manifest import load_manifest
from app.collection.models import CourseManifest, CourseVideo
from app.config import settings
from app.db.database import get_connection, migrate_batch_schema
from app.jobs.aggregator import CourseLevelAggregator
from app.jobs.concurrency import ConcurrencyController
from app.jobs.models import VideoStatus
from app.jobs.processor import VideoProcessor
from app.jobs.progress import ProgressTracker
from app.jobs.report import ReportGenerator
from app.llm.client import OpenAICompatibleClient

logger = logging.getLogger(__name__)


class JobRunner:
    """Orchestrates a concurrent batch run of the single-video pipeline.

    Loads a CourseManifest, upserts videos into the DB, creates one shared
    OpenAICompatibleClient and VideoProcessor, processes pending videos
    concurrently via ConcurrencyController + asyncio.gather, and produces
    a processing report on completion.

    On interrupt (KeyboardInterrupt) or video failure, the batch state is
    preserved in the DB for resume.
    """

    def __init__(
        self,
        manifest_path: Path,
        resume: bool = False,
        limit: int | None = None,
        skip_existing: bool = False,
        output_dir: Path | None = None,
        concurrency: int | None = None,
        retry_failed: bool = False,
    ) -> None:
        self._manifest_path = manifest_path
        self._resume = resume
        self._limit = limit
        self._skip_existing = skip_existing
        self._output_dir = output_dir or Path(".")
        self._concurrency = concurrency
        self._retry_failed = retry_failed

    async def run(self) -> None:
        """Execute the batch. Called once via the CLI entry point.

        Single event loop - no nested event loops (CONC-03).
        """
        t0 = time.monotonic()

        # Ensure schema is migrated before any DB operations
        migrate_batch_schema()

        # Load manifest
        manifest = load_manifest(self._manifest_path)
        logger.info(
            f"Loaded manifest: {manifest.course_title} "
            f"({len(manifest.videos)} videos)"
        )

        # Upsert collection + videos into DB
        collection_id = self._upsert_collection_and_videos(manifest)
        progress = ProgressTracker(collection_id)

        # Handle retry_failed mode: only reprocess FAILED videos
        if self._retry_failed:
            failed_videos = progress.get_failed_videos()
            if not failed_videos:
                logger.info("No FAILED videos to retry")
                elapsed = time.monotonic() - t0
                report = ReportGenerator.generate(collection_id, elapsed)
                logger.info(report)
                return
            # Collect only FAILED video IDs
            pending_ids = [row["id"] for row in failed_videos]
            logger.info(f"Retrying {len(pending_ids)} FAILED video(s)")
            # Reset each to PENDING with incremented retry_count
            for row in failed_videos:
                vid = row["id"]
                new_retry = row.get("retry_count", 0) + 1
                progress.transition(
                    vid, VideoStatus.PENDING,
                    retry_count=new_retry,
                    error=None,
                )
        else:
            # Normal mode: handle resume (existing logic)
            if self._resume:
                max_retries = settings.batch_max_retries
                skipped = progress.handle_resume(max_retries)
                if skipped > 0:
                    logger.warning(
                        f"Resume: {skipped} video(s) exceeded max retries "
                        f"({max_retries}) and were auto-skipped"
                    )

            # Get pending videos (excludes COMPLETE and SKIPPED)
            pending_ids = progress.get_pending_videos()

        # Apply limit
        if self._limit is not None and self._limit > 0:
            pending_ids = pending_ids[: self._limit]

        if not pending_ids:
            logger.info("No pending videos - all videos already processed")
            elapsed = time.monotonic() - t0
            report = ReportGenerator.generate(collection_id, elapsed)
            logger.info(report)
            return

        logger.info(f"Processing {len(pending_ids)} video(s)")

        # Build video lookup: DB id -> CourseVideo
        video_map = self._build_video_map(manifest, collection_id)

        # Create ONE shared LLM client (anti-pattern: re-creating per video)
        llm_client = OpenAICompatibleClient()
        logger.info(f"LLM client: model={llm_client.model}")

        # Create ONE VideoProcessor (reused across all videos)
        processor = VideoProcessor(
            client=llm_client,
            progress=progress,
            output_dir=self._output_dir,
            skip_existing=self._skip_existing,
        )

        # Concurrent processing via ConcurrencyController + asyncio.gather
        controller = ConcurrencyController(max_concurrent=self._concurrency)

        async def _process_one(video_db_id: int) -> None:
            """Process a single video. Called concurrently via gather."""
            video = video_map.get(video_db_id)
            if video is None:
                progress.transition(
                    video_db_id,
                    VideoStatus.SKIPPED,
                    error="Video not found in manifest",
                )
                logger.warning(
                    f"Video DB id {video_db_id} not found in manifest - skipping"
                )
                return
            try:
                await controller.run_with_limit(
                    processor.process(video, video_db_id)
                )
            except Exception as exc:
                logger.error(
                    f"Video {video.order} '{video.title}' failed: {exc}",
                    exc_info=True,
                )
                progress.transition(
                    video_db_id,
                    VideoStatus.FAILED,
                    error=str(exc),
                )

        tasks = [_process_one(vid) for vid in pending_ids]
        await asyncio.gather(*tasks, return_exceptions=True)

        # Phase 2: Course-level aggregation
        completed_count = progress.get_stats().get("complete", 0)
        if completed_count > 0:
            logger.info(f"Starting course-level aggregation ({completed_count} completed videos)...")
            aggregator = CourseLevelAggregator(
                client=llm_client,
                manifest=manifest,
                collection_id=collection_id,
                output_dir=self._output_dir,
            )
            agg_results = await aggregator.generate_all()
            succeeded = sum(1 for v in agg_results.values() if v)
            logger.info(f"Aggregation complete: {succeeded}/{len(agg_results)} types succeeded")
        else:
            logger.info("No completed videos — skipping course-level aggregation")

        # Generate and display report
        elapsed = time.monotonic() - t0
        report = ReportGenerator.generate(collection_id, elapsed)
        logger.info("\n" + report)

    def _upsert_collection_and_videos(self, manifest: CourseManifest) -> int:
        """Insert or update the collection and all videos in the DB.

        Returns the collection_id for ProgressTracker.
        Uses source_url to match existing collections (same manifest = same collection).
        """
        conn = get_connection()
        now = datetime.now(timezone.utc).isoformat()

        # Upsert collection
        existing = conn.execute(
            "SELECT id FROM collections WHERE source_url = ?",
            (manifest.source_url,),
        ).fetchone()

        if existing:
            collection_id = existing["id"]
            conn.execute(
                """UPDATE collections SET
                   title = ?, subject = ?, course = ?,
                   video_count = ?, updated_at = ?
                   WHERE id = ?""",
                (
                    manifest.course_title,
                    manifest.subject,
                    manifest.course,
                    len(manifest.videos),
                    now,
                    collection_id,
                ),
            )
        else:
            cursor = conn.execute(
                """INSERT INTO collections
                   (title, source_url, subject, course, video_count, status, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, 'active', ?, ?)""",
                (
                    manifest.course_title,
                    manifest.source_url,
                    manifest.subject,
                    manifest.course,
                    len(manifest.videos),
                    now,
                    now,
                ),
            )
            collection_id = cursor.lastrowid

        # Upsert videos: match on collection_id + order_index
        for video in manifest.videos:
            existing_video = conn.execute(
                """SELECT id FROM collection_videos
                   WHERE collection_id = ? AND order_index = ?""",
                (collection_id, video.order),
            ).fetchone()

            if existing_video:
                # Update existing video row (title, metadata may have changed)
                conn.execute(
                    """UPDATE collection_videos SET
                       chapter = ?, title = ?, bvid = ?, aid = ?,
                       cid = ?, page = ?, url = ?, duration = ?,
                       updated_at = ?
                       WHERE id = ?""",
                    (
                        video.chapter,
                        video.title,
                        video.bvid,
                        video.aid,
                        video.cid,
                        video.page,
                        video.url,
                        video.duration,
                        now,
                        existing_video["id"],
                    ),
                )
                # Do NOT reset status - preserve processing state
            else:
                # Insert new video as PENDING
                conn.execute(
                    """INSERT INTO collection_videos
                       (collection_id, order_index, chapter, title, bvid, aid,
                        cid, page, url, duration, status, created_at, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?)""",
                    (
                        collection_id,
                        video.order,
                        video.chapter,
                        video.title,
                        video.bvid,
                        video.aid,
                        video.cid,
                        video.page,
                        video.url,
                        video.duration,
                        now,
                        now,
                    ),
                )

        conn.commit()
        conn.close()
        return collection_id

    def _build_video_map(
        self, manifest: CourseManifest, collection_id: int
    ) -> dict[int, CourseVideo]:
        """Build a lookup from DB video ID to CourseVideo model.

        Used by the processing loop to get the CourseVideo for each pending DB row.
        """
        conn = get_connection()
        rows = conn.execute(
            """SELECT id, order_index FROM collection_videos
               WHERE collection_id = ?""",
            (collection_id,),
        ).fetchall()
        conn.close()

        # Build order_index -> DB id mapping
        db_id_by_order: dict[int, int] = {
            row["order_index"]: row["id"] for row in rows
        }

        # Build DB id -> CourseVideo mapping
        result: dict[int, CourseVideo] = {}
        for video in manifest.videos:
            db_id = db_id_by_order.get(video.order)
            if db_id is not None:
                result[db_id] = video

        return result
