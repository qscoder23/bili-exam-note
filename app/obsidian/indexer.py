from __future__ import annotations

from pathlib import Path

from app.collection.models import CourseManifest, CourseVideo
from app.obsidian.filename import video_note_filename


def build_video_index(videos: list[CourseVideo], chapter_dirs: dict[str, Path]) -> str:
    """Generate a Markdown index linking to all video notes."""
    lines = ["# 视频索引\n"]
    current_chapter = ""
    for video in videos:
        if video.chapter != current_chapter:
            current_chapter = video.chapter
            lines.append(f"\n## {current_chapter}\n")
        filename = video_note_filename(order=video.order, title=video.title)
        note_ref = filename.replace(".md", "")
        lines.append(f"- [[{note_ref}]] — {video.title}")
    return "\n".join(lines) + "\n"


def build_concept_index(concepts: list[str]) -> str:
    """Generate a concept index page with backlinks."""
    lines = ["# 概念索引\n"]
    for c in sorted(set(concepts)):
        lines.append(f"- [[{c}]]")
    return "\n".join(lines) + "\n"
