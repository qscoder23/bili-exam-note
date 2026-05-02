from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from app.collection.models import CourseManifest, CourseChapter
from app.obsidian.filename import safe_filename


@dataclass
class VaultPaths:
    """Resolved paths within a vault for a specific course."""
    course_root: Path
    chapters_dir: Path
    concepts_dir: Path
    mindmap_dir: Path
    transcripts_dir: Path


class VaultManager:
    """Manages Obsidian vault folder structure for course collections."""

    def __init__(self, vault_root: Path) -> None:
        self._vault_root = Path(vault_root)

    def resolve_course_root(self, manifest: CourseManifest) -> Path:
        """Determine the course root directory from the manifest."""
        parts: list[str] = []
        if manifest.subject:
            parts.append(safe_filename(manifest.subject, max_len=40))
        course_dir = safe_filename(
            f"{manifest.course}_{manifest.course_title}" if manifest.course else manifest.course_title,
            max_len=60,
        )
        parts.append(course_dir)
        return self._vault_root.joinpath(*parts)

    def resolve_paths(self, manifest: CourseManifest) -> VaultPaths:
        course_root = self.resolve_course_root(manifest)
        return VaultPaths(
            course_root=course_root,
            chapters_dir=course_root / "章节",
            concepts_dir=course_root / "概念",
            mindmap_dir=course_root / "思维导图",
            transcripts_dir=course_root / "原始转写",
        )

    def ensure_course_structure(self, manifest: CourseManifest) -> VaultPaths:
        """Create the full course folder structure. Idempotent."""
        paths = self.resolve_paths(manifest)
        paths.course_root.mkdir(parents=True, exist_ok=True)
        paths.chapters_dir.mkdir(exist_ok=True)
        paths.concepts_dir.mkdir(exist_ok=True)
        paths.mindmap_dir.mkdir(exist_ok=True)
        paths.transcripts_dir.mkdir(exist_ok=True)
        return paths

    def ensure_chapter_dir(self, paths: VaultPaths, chapter: CourseChapter) -> Path:
        """Create a chapter subdirectory. Returns the chapter path."""
        chapter_dir_name = safe_filename(
            f"{chapter.order:02d}_{chapter.name}", max_len=60
        )
        chapter_path = paths.chapters_dir / chapter_dir_name
        chapter_path.mkdir(exist_ok=True)
        return chapter_path

    def video_note_path(
        self, chapter_path: Path, order: int, title: str
    ) -> Path:
        """Generate the file path for a video note Markdown file."""
        from app.obsidian.filename import video_note_filename

        filename = video_note_filename(order=order, title=title)
        return chapter_path / filename

    def list_existing_video_files(self, chapter_path: Path) -> set[str]:
        """Return set of existing note filenames in a chapter directory."""
        if not chapter_path.exists():
            return set()
        return {f.name for f in chapter_path.glob("*.md")}
