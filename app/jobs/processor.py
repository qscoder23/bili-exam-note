from __future__ import annotations

import json
import logging
from pathlib import Path

from app.bilibili.subtitle import fetch_subtitle
from app.collection.models import CourseVideo
from app.jobs.models import VideoStatus
from app.jobs.progress import ProgressTracker
from app.llm.client import OpenAICompatibleClient
from app.obsidian.filename import video_note_filename
from app.obsidian.templates import render_video_note
from app.transcript.cleaner import clean_transcript
from app.transcript.chunker import chunk_transcript

logger = logging.getLogger(__name__)


class VideoProcessor:
    """Wraps the existing single-video pipeline for batch processing.

    One instance is created per batch run (by JobRunner). The caller provides
    one shared OpenAICompatibleClient and ProgressTracker. process() is called
    once per video and reports state transitions between each pipeline stage.

    Exceptions at any stage propagate to the caller — JobRunner catches them
    and records the error via ProgressTracker.transition(FAILED).
    """

    def __init__(
        self,
        client: OpenAICompatibleClient,
        progress: ProgressTracker,
        output_dir: Path | None = None,
        skip_existing: bool = False,
    ) -> None:
        self._client = client
        self._progress = progress
        self._output_dir = output_dir or Path(".")
        self._skip_existing = skip_existing

    async def process(self, video: CourseVideo, video_db_id: int) -> None:
        """Run the full single-video pipeline for one video.

        Stages: subtitle fetch -> clean -> chunk -> LLM summarize -> render -> write.
        Each stage boundary calls ProgressTracker.transition().
        Exceptions propagate to caller (JobRunner handles error isolation).

        Args:
            video: CourseVideo from the manifest (has bvid, cid, title, order, etc.).
            video_db_id: The collection_videos.id row for ProgressTracker updates.
        """
        bvid = video.bvid
        cid = video.cid

        if not bvid or not cid:
            raise ValueError(
                f"Video {video.order} '{video.title}' missing bvid or cid: "
                f"bvid={bvid}, cid={cid}"
            )

        # Stage 1: Fetch subtitle
        self._progress.transition(video_db_id, VideoStatus.FETCHING_SUBTITLE)
        segments, source = fetch_subtitle(bvid, cid)
        logger.info(
            f"Video {video.order}: subtitle from {source.value} "
            f"({len(segments)} segments)"
        )

        if not segments:
            raise ValueError(
                f"Video {video.order}: fetch_subtitle returned 0 segments"
            )

        # Stage 2: Clean and chunk transcript
        self._progress.transition(video_db_id, VideoStatus.CLEANING)
        cleaned = clean_transcript(segments)

        self._progress.transition(video_db_id, VideoStatus.CHUNKING)
        chunks = chunk_transcript(cleaned)
        transcript_text = "\n".join(s.text for s in cleaned)

        is_long = len(chunks) > 3 or len(transcript_text) >= 6000
        logger.info(
            f"Video {video.order}: {len(cleaned)} segments cleaned, "
            f"{len(chunks)} chunks ({'long' if is_long else 'short'} mode)"
        )

        # Stage 3: LLM summarization
        _tokens_before = self._client.total_usage["total_tokens"]
        if is_long:
            self._progress.transition(video_db_id, VideoStatus.SUMMARIZING)
            from app.llm.summarizer import summarize_chunks, generate_video_note
            chunk_summaries = await summarize_chunks(self._client, chunks)
            note = await generate_video_note(self._client, chunk_summaries)
        else:
            self._progress.transition(video_db_id, VideoStatus.GENERATING_NOTE)
            from app.llm.summarizer import generate_video_note_direct
            note = await generate_video_note_direct(self._client, transcript_text)

        _tokens_after = self._client.total_usage["total_tokens"]
        _video_token_total = _tokens_after - _tokens_before
        if _video_token_total > 0:
            self._progress.set_token_usage(video_db_id, _video_token_total)

        # Stage 4: Render markdown and write to file
        self._progress.transition(video_db_id, VideoStatus.WRITING)

        markdown = render_video_note(
            title=note.title or video.title,
            course="",
            subject="",
            collection="",
            chapter=video.chapter,
            bvid=bvid,
            cid=cid,
            url=video.url,
            duration=video.duration,
            one_sentence_summary=note.one_sentence_summary,
            knowledge_outline=note.knowledge_outline,
            core_concepts=note.core_concepts,
            exam_points=[ep.model_dump() for ep in note.exam_points],
            confusing_points=[cp.model_dump() for cp in note.confusing_points],
            recitable_summary=note.recitable_summary,
            flashcards=[fc.model_dump() for fc in note.flashcards],
            mermaid_mindmap=note.mermaid_mindmap,
            timeline=[ti.model_dump() for ti in note.timeline],
            related_concepts=note.related_concepts,
        )

        filename = video_note_filename(order=video.order, title=video.title)
        output_path = self._output_dir / filename
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(markdown, encoding="utf-8")

        # Save structured note to DB for aggregation
        from app.db.database import get_connection
        video_key = f"{bvid}_{cid}"
        note_json = note.model_dump_json()
        conn = get_connection()
        conn.execute(
            """INSERT OR REPLACE INTO notes
               (video_key, markdown, path, structured_json, created_at, updated_at)
               VALUES (?, ?, ?, ?, datetime('now'), datetime('now'))""",
            (video_key, markdown, str(output_path), note_json),
        )
        conn.commit()
        conn.close()
        logger.debug(f"Saved note to DB: {video_key}")

        self._progress.transition(video_db_id, VideoStatus.COMPLETE)
        logger.info(f"Video {video.order}: COMPLETE -> {output_path}")
