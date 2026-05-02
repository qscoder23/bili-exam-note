from __future__ import annotations

from pathlib import Path

from app.collection.models import CourseManifest
from app.obsidian.templates import render_video_note
from app.obsidian.vault import VaultManager, VaultPaths


class NoteWriter:
    """Writes Markdown notes into an Obsidian vault structure."""

    def __init__(self, vault: VaultManager, dry_run: bool = False) -> None:
        self._vault = vault
        self.dry_run = dry_run

    def write_video_note(
        self,
        chapter_path: Path,
        order: int,
        title: str,
        bvid: str | None = None,
        cid: int | None = None,
        url: str | None = None,
        duration: int | None = None,
        course: str | None = None,
        subject: str | None = None,
        collection: str | None = None,
        chapter: str | None = None,
    ) -> Path | None:
        """Write a single video note. Returns path, or None if skipped (dry-run)."""
        file_path = self._vault.video_note_path(chapter_path, order, title)

        content = render_video_note(
            title=title,
            course=course,
            subject=subject,
            collection=collection,
            chapter=chapter,
            bvid=bvid,
            cid=cid,
            url=url,
            duration=duration,
        )

        if self.dry_run:
            return None

        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")
        return file_path

    def write_overview_pages(
        self, paths: VaultPaths, manifest: CourseManifest
    ) -> list[Path]:
        """Write all course overview pages. Returns list of written paths."""
        from app.obsidian.templates import (
            render_course_overview,
            render_knowledge_map,
            render_exam_points_page,
            render_review_plan,
            render_error_collection,
            render_flashcards_summary,
        )

        overview_pages = [
            ("00_课程总览.md", render_course_overview(
                course_title=manifest.course_title,
                subject=manifest.subject,
                course=manifest.course,
                uploader=manifest.uploader,
                source_url=manifest.source_url,
                chapters=[
                    {"name": ch.name, "videos": [v.model_dump() for v in ch.videos]}
                    for ch in manifest.chapters
                ] if manifest.chapters else None,
                video_count=len(manifest.videos),
            )),
            ("01_知识图谱.md", render_knowledge_map(
                course_title=manifest.course_title,
                subject=manifest.subject,
                course=manifest.course,
            )),
            ("02_高频考点汇总.md", render_exam_points_page(
                course_title=manifest.course_title,
                subject=manifest.subject,
                course=manifest.course,
            )),
            ("03_复习路线.md", render_review_plan(
                course_title=manifest.course_title,
                subject=manifest.subject,
                course=manifest.course,
            )),
            ("04_错题与易混点.md", render_error_collection(
                course_title=manifest.course_title,
                subject=manifest.subject,
                course=manifest.course,
            )),
            ("05_闪卡汇总.md", render_flashcards_summary(
                course_title=manifest.course_title,
                subject=manifest.subject,
                course=manifest.course,
            )),
        ]

        written: list[Path] = []
        for filename, content in overview_pages:
            file_path = paths.course_root / filename
            if not self.dry_run:
                file_path.write_text(content, encoding="utf-8")
            written.append(file_path)

        return written

    def write_all_video_notes(
        self,
        manifest: CourseManifest,
        paths: VaultPaths,
        skip_existing: bool = False,
    ) -> list[Path]:
        """Write all video notes from manifest. Returns list of written paths."""
        import logging
        logger = logging.getLogger(__name__)
        written: list[Path] = []

        # Build chapter lookup
        chapter_map: dict[str, Path] = {}
        for ch in manifest.chapters:
            chapter_map[ch.name] = self._vault.ensure_chapter_dir(paths, ch)

        for video in manifest.videos:
            chapter_name = video.chapter
            if chapter_name not in chapter_map:
                # Create chapter dir for this video's chapter
                from app.collection.models import CourseChapter
                temp_chapter = CourseChapter(
                    order=video.order,
                    name=chapter_name,
                )
                chapter_map[chapter_name] = self._vault.ensure_chapter_dir(paths, temp_chapter)

            ch_path = chapter_map[chapter_name]

            if skip_existing:
                existing = self._vault.list_existing_video_files(ch_path)
                from app.obsidian.filename import video_note_filename
                target_name = video_note_filename(order=video.order, title=video.title)
                if target_name in existing:
                    logger.info(f"跳过已存在: {target_name}")
                    continue

            file_path = self.write_video_note(
                chapter_path=ch_path,
                order=video.order,
                title=video.title,
                bvid=video.bvid,
                cid=video.cid,
                url=video.url,
                duration=video.duration,
                course=manifest.course,
                subject=manifest.subject,
                collection=manifest.course_title,
                chapter=video.chapter,
            )
            if file_path:
                written.append(file_path)

        return written
