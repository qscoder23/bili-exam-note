from __future__ import annotations

import asyncio
import json
import logging

from pydantic import BaseModel

from app.jobs.concurrency import ConcurrencyController
from app.llm.client import OpenAICompatibleClient
from app.llm.prompts import (
    build_chunk_summary_messages,
    build_final_note_messages,
    build_single_video_messages,
)
from app.llm.schemas import StructuredVideoNote
from app.transcript.models import TranscriptChunk

logger = logging.getLogger(__name__)


class ChunkSummary(BaseModel):
    summary: str
    concepts: list[str] = []
    exam_points: list[dict] = []
    examples: list[str] = []
    confusing_pairs: list[dict] = []


async def summarize_chunk(
    client: OpenAICompatibleClient,
    chunk: TranscriptChunk,
) -> ChunkSummary:
    """Send a single transcript chunk to LLM for structured summarization."""
    messages = build_chunk_summary_messages(chunk.text)
    result = await client.chat_json(messages, ChunkSummary, temperature=0.2)
    return result  # type: ignore[return-value]


async def summarize_chunks(
    client: OpenAICompatibleClient,
    chunks: list[TranscriptChunk],
    controller: ConcurrencyController | None = None,
) -> list[ChunkSummary]:
    """Summarize all transcript chunks in parallel via asyncio.TaskGroup.

    Each chunk's LLM call is gated through ConcurrencyController
    (semaphore + rate limiter) to prevent API overload.
    """
    if controller is None:
        controller = ConcurrencyController()

    results: dict[int, ChunkSummary] = {}

    async def _process_one(idx: int, chunk: TranscriptChunk) -> None:
        logger.info(f"Summarizing chunk {idx + 1}/{len(chunks)} ({len(chunk.text)} chars)")
        summary = await controller.run_with_limit(summarize_chunk(client, chunk))
        results[idx] = summary

    async with asyncio.TaskGroup() as tg:
        for i, chunk in enumerate(chunks):
            tg.create_task(_process_one(i, chunk))

    logger.info(
        f"Summarized {len(chunks)} chunks in parallel "
        f"({len(chunks)} concurrent LLM calls)"
    )
    return [results[i] for i in range(len(chunks))]


async def generate_video_note(
    client: OpenAICompatibleClient,
    chunk_summaries: list[ChunkSummary],
) -> StructuredVideoNote:
    """Combine chunk summaries into a final StructuredVideoNote."""
    # Format summaries for the prompt
    summaries_text_parts: list[str] = []
    for i, cs in enumerate(chunk_summaries):
        summaries_text_parts.append(
            f"## 片段 {i + 1}\n"
            f"摘要: {cs.summary}\n"
            f"概念: {', '.join(cs.concepts)}\n"
            f"考点: {json.dumps(cs.exam_points, ensure_ascii=False)}\n"
            f"易混: {json.dumps(cs.confusing_pairs, ensure_ascii=False)}\n"
        )

    combined = "\n\n".join(summaries_text_parts)
    messages = build_final_note_messages(combined)
    result = await client.chat_json(messages, StructuredVideoNote, temperature=0.2)
    return result  # type: ignore[return-value]


async def generate_video_note_direct(
    client: OpenAICompatibleClient,
    transcript_text: str,
) -> StructuredVideoNote:
    """Generate a video note directly from full transcript (for short videos)."""
    messages = build_single_video_messages(transcript_text)
    result = await client.chat_json(messages, StructuredVideoNote, temperature=0.2)
    return result  # type: ignore[return-value]
