from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from app.collection.models import CourseManifest
from app.db.database import get_connection
from app.llm.client import OpenAICompatibleClient
from app.llm.prompts import (
    build_collection_overview_messages,
    build_exam_points_summary_messages,
    build_course_mindmap_messages,
    build_flashcards_summary_messages,
    build_concept_cards_messages,
)
from app.obsidian.templates import (
    render_course_overview,
    render_knowledge_map,
    render_exam_points_page,
    render_flashcards_summary,
)

logger = logging.getLogger(__name__)

# ~6000 token threshold (~12000 Chinese chars) for switching to hierarchical mode
_HIERARCHICAL_CHAR_THRESHOLD = 12000


class CourseLevelAggregator:
    """Generate course-level content after all video processing completes.

    Loads completed notes from DB, groups by chapter, and runs 5 aggregation
    types: overview, mindmap, exam points, flashcards, concept cards.
    Uses hierarchical (per-chapter-then-course) summarization when content
    exceeds the token threshold to prevent context window errors (AGGR-06).
    """

    def __init__(
        self,
        client: OpenAICompatibleClient,
        manifest: CourseManifest,
        collection_id: int,
        output_dir: Path,
    ) -> None:
        self._client = client
        self._manifest = manifest
        self._collection_id = collection_id
        self._output_dir = Path(output_dir)
        self._subject = (manifest.subject or "") + (" " + manifest.course if manifest.course else "")

    async def generate_all(self) -> dict[str, bool]:
        """Run all 5 aggregation types. Returns dict of type -> success."""
        results: dict[str, bool] = {}
        for agg_type, method in [
            ("overview", self._generate_overview),
            ("mindmap", self._generate_mindmap),
            ("exam_points", self._generate_exam_points),
            ("flashcards", self._generate_flashcards),
            ("concept_cards", self._generate_concept_cards),
        ]:
            logger.info(f"Generating {agg_type} ...")
            try:
                await method()
                results[agg_type] = True
                logger.info(f"{agg_type}: done")
            except Exception as exc:
                logger.error(f"{agg_type} failed: {exc}", exc_info=True)
                results[agg_type] = False
        return results

    # --- Internal helpers ---

    def _load_notes(self) -> list[dict]:
        """Load all completed video notes from DB, grouped by chapter."""
        conn = get_connection()
        rows = conn.execute(
            """SELECT cv.chapter, cv.order_index, cv.title, cv.bvid, cv.cid,
                      n.structured_json
               FROM collection_videos cv
               JOIN notes n ON n.video_key = cv.bvid || '_' || cv.cid
               WHERE cv.collection_id = ? AND cv.status = 'complete'
               ORDER BY cv.order_index""",
            (self._collection_id,),
        ).fetchall()
        conn.close()
        return [dict(row) for row in rows]

    def _group_by_chapter(self, notes: list[dict]) -> dict[str, list[dict]]:
        """Group notes by chapter name. Returns {chapter_name: [notes]}."""
        groups: dict[str, list[dict]] = {}
        for note in notes:
            chapter = note.get("chapter", "未分类")
            if chapter not in groups:
                groups[chapter] = []
            groups[chapter].append(note)
        return groups

    def _extract_for_type(self, notes: list[dict], agg_type: str) -> str:
        """Extract relevant fields from structured_json for a given aggregation type."""
        parts: list[str] = []
        for note in notes:
            try:
                data = json.loads(note["structured_json"])
            except (json.JSONDecodeError, TypeError):
                continue
            title = data.get("title", note.get("title", ""))
            if agg_type == "overview":
                parts.append(
                    f"## {title}\n"
                    f"一句话总结: {data.get('one_sentence_summary', '')}\n"
                    f"知识脉络: {json.dumps(data.get('knowledge_outline', []), ensure_ascii=False)}\n"
                )
            elif agg_type == "exam_points":
                eps = data.get("exam_points", [])
                if eps:
                    parts.append(f"## {title}\n" + json.dumps(eps, ensure_ascii=False))
            elif agg_type == "mindmap":
                mm = data.get("mermaid_mindmap", "")
                outline = data.get("knowledge_outline", [])
                if mm or outline:
                    parts.append(f"## {title}\n{mm}\n{json.dumps(outline, ensure_ascii=False)}")
            elif agg_type == "flashcards":
                fcs = data.get("flashcards", [])
                if fcs:
                    parts.append(f"## {title}\n" + json.dumps(fcs, ensure_ascii=False))
            elif agg_type == "concept_cards":
                concepts = data.get("core_concepts", [])
                if concepts:
                    parts.append(f"## {title}\n{', '.join(concepts)}")
        return "\n\n".join(parts)

    async def _aggregate_with_hierarchy(
        self, notes: list[dict], agg_type: str, build_messages_fn, temperature: float = 0.3
    ) -> str:
        """Run aggregation with automatic hierarchical fallback.

        If combined extracted text exceeds _HIERARCHICAL_CHAR_THRESHOLD,
        summarize by chapter first, then aggregate chapter summaries.
        Otherwise, send directly.
        """
        combined = self._extract_for_type(notes, agg_type)
        if not combined.strip():
            return ""

        if len(combined) >= _HIERARCHICAL_CHAR_THRESHOLD:
            return await self._hierarchical_aggregate(notes, agg_type, build_messages_fn, temperature)
        else:
            messages = build_messages_fn(combined, self._subject)
            return await self._client.chat(messages, temperature=temperature)

    async def _hierarchical_aggregate(
        self, notes: list[dict], agg_type: str, build_messages_fn, temperature: float
    ) -> str:
        """Per-chapter aggregation, then course-level from chapter summaries."""
        groups = self._group_by_chapter(notes)
        chapter_summaries: list[str] = []
        for chapter_name, chapter_notes in groups.items():
            chapter_text = self._extract_for_type(chapter_notes, agg_type)
            if not chapter_text.strip():
                continue
            messages = build_messages_fn(chapter_text, self._subject)
            summary = await self._client.chat(messages, temperature=temperature)
            chapter_summaries.append(f"## {chapter_name}\n{summary}")
            logger.debug(f"Chapter '{chapter_name}': summarized ({len(chapter_text)} chars)")

        combined = "\n\n".join(chapter_summaries)
        if len(combined) >= _HIERARCHICAL_CHAR_THRESHOLD:
            # Recursive: if still too large, re-aggregate
            logger.warning(f"Chapter summaries still exceed threshold ({len(combined)} chars), re-aggregating")
            return await self._client.chat(
                build_messages_fn(combined, self._subject),
                temperature=temperature,
            )
        else:
            return await self._client.chat(
                build_messages_fn(combined, self._subject),
                temperature=temperature,
            )

    def _cache_result(self, agg_type: str, markdown: str) -> None:
        """Cache aggregation result in collection_aggregations table."""
        conn = get_connection()
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            """INSERT OR REPLACE INTO collection_aggregations
               (collection_id, aggregation_type, markdown, generated_at)
               VALUES (?, ?, ?, ?)""",
            (self._collection_id, agg_type, markdown, now),
        )
        conn.commit()
        conn.close()

    # --- Per-type generators ---

    async def _generate_overview(self) -> None:
        notes = self._load_notes()
        if not notes:
            logger.warning("No completed notes found for overview generation")
            return
        knowledge = await self._aggregate_with_hierarchy(
            notes, "overview", build_collection_overview_messages
        )
        chapters = []
        if self._manifest.chapters:
            for ch in self._manifest.chapters:
                chapters.append({"name": ch.name, "videos": [v.model_dump() for v in ch.videos]})
        md = render_course_overview(
            course_title=self._manifest.course_title,
            subject=self._manifest.subject,
            course=self._manifest.course,
            uploader=self._manifest.uploader,
            source_url=self._manifest.source_url,
            chapters=chapters if chapters else None,
            video_count=len(self._manifest.videos),
            knowledge_context=knowledge,
            study_recommendations="",
        )
        self._write_and_cache("overview", "00_课程总览.md", md)

    async def _generate_mindmap(self) -> None:
        notes = self._load_notes()
        if not notes:
            logger.warning("No completed notes for mindmap generation")
            return
        mindmap = await self._aggregate_with_hierarchy(
            notes, "mindmap", build_course_mindmap_messages, temperature=0.2
        )
        md = render_knowledge_map(
            course_title=self._manifest.course_title,
            subject=self._manifest.subject,
            course=self._manifest.course,
            mermaid_mindmap=mindmap,
            related_concepts_text="",
        )
        self._write_and_cache("mindmap", "01_知识图谱.md", md)

    async def _generate_exam_points(self) -> None:
        notes = self._load_notes()
        if not notes:
            logger.warning("No completed notes for exam points generation")
            return
        content = await self._aggregate_with_hierarchy(
            notes, "exam_points", build_exam_points_summary_messages
        )
        md = render_exam_points_page(
            course_title=self._manifest.course_title,
            subject=self._manifest.subject,
            course=self._manifest.course,
            exam_points_content=content,
        )
        self._write_and_cache("exam_points", "02_高频考点汇总.md", md)

    async def _generate_flashcards(self) -> None:
        notes = self._load_notes()
        if not notes:
            logger.warning("No completed notes for flashcards generation")
            return
        content = await self._aggregate_with_hierarchy(
            notes, "flashcards", build_flashcards_summary_messages
        )
        md = render_flashcards_summary(
            course_title=self._manifest.course_title,
            subject=self._manifest.subject,
            course=self._manifest.course,
            flashcards_content=content,
        )
        self._write_and_cache("flashcards", "05_闪卡汇总.md", md)

    async def _generate_concept_cards(self) -> None:
        """Generate individual concept card .md files in concepts/ directory."""
        notes = self._load_notes()
        if not notes:
            logger.warning("No completed notes for concept cards generation")
            return
        combined = self._extract_for_type(notes, "concept_cards")
        if not combined.strip():
            return
        messages = build_concept_cards_messages(combined, self._subject)
        response = await self._client.chat(messages, temperature=0.3)

        concepts_dir = self._output_dir / "概念"
        concepts_dir.mkdir(parents=True, exist_ok=True)

        # The LLM returns a list of concept definitions with [[links]]
        # We split on ## headers to get individual concepts
        cards = response.split("\n## ")
        for i, card in enumerate(cards):
            card = card.strip()
            if not card:
                continue
            # Extract concept name from the first line
            lines = card.split("\n")
            name = lines[0].lstrip("# ").strip()
            if not name:
                continue
            safe_name = name.replace("/", "-").replace("\\", "-")[:50]
            file_path = concepts_dir / f"{safe_name}.md"
            file_path.write_text(
                f"---\ntype: concept-card\ncourse: {self._manifest.course or ''}\n"
                f"subject: {self._manifest.subject or ''}\n"
                f"created: {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}\n"
                f"tags:\n  - 考研\n  - 概念卡片\n---\n\n{card}",
                encoding="utf-8",
            )
        self._cache_result("concept_cards", f"Generated {len(cards)} concept cards")

    def _write_and_cache(self, agg_type: str, filename: str, markdown: str) -> None:
        """Write aggregation output to file and cache in DB."""
        file_path = self._output_dir / filename
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(markdown, encoding="utf-8")
        self._cache_result(agg_type, markdown)
        logger.info(f"  written: {file_path}")
