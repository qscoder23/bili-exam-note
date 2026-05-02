import tempfile
from pathlib import Path

from app.collection.models import CourseManifest, CourseVideo, CourseChapter
from app.obsidian.vault import VaultManager, VaultPaths
from app.obsidian.writer import NoteWriter
from app.obsidian.templates import (
    render_video_note,
    render_course_overview,
    render_knowledge_map,
    render_exam_points_page,
    render_review_plan,
    render_error_collection,
    render_flashcards_summary,
)


SAMPLE_MANIFEST = CourseManifest(
    course_title="王道考研 计算机组成原理",
    source_url="https://www.bilibili.com/video/BV1ps4y1d73V",
    subject="408",
    course="计算机组成原理",
    uploader="王道计算机考研",
    videos=[
        CourseVideo(order=1, chapter="课程导学", title="课程日程指南", bvid="BV1ps4y1d73V", cid=111111, page=1, duration=277, url="https://www.bilibili.com/video/BV1ps4y1d73V?p=1"),
        CourseVideo(order=2, chapter="第1章", title="计算机的发展", bvid="BV1ps4y1d73V", cid=222222, page=2, duration=420, url="https://www.bilibili.com/video/BV1ps4y1d73V?p=2"),
    ],
    chapters=[
        CourseChapter(order=1, name="课程导学"),
        CourseChapter(order=2, name="第1章"),
    ],
)


class TestVaultManager:
    def test_resolve_course_root(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            vm = VaultManager(Path(tmpdir))
            root = vm.resolve_course_root(SAMPLE_MANIFEST)
            assert "408" in str(root)
            assert "计算机组成原理" in str(root)
            assert "王道考研" in str(root)

    def test_ensure_course_structure_creates_dirs(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            vm = VaultManager(Path(tmpdir))
            paths = vm.ensure_course_structure(SAMPLE_MANIFEST)
            assert paths.course_root.exists()
            assert paths.chapters_dir.exists()
            assert paths.concepts_dir.exists()
            assert paths.mindmap_dir.exists()
            assert paths.transcripts_dir.exists()

    def test_ensure_course_structure_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            vm = VaultManager(Path(tmpdir))
            paths1 = vm.ensure_course_structure(SAMPLE_MANIFEST)
            paths2 = vm.ensure_course_structure(SAMPLE_MANIFEST)
            assert paths1.course_root == paths2.course_root

    def test_ensure_chapter_dir(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            vm = VaultManager(Path(tmpdir))
            paths = vm.ensure_course_structure(SAMPLE_MANIFEST)
            ch = CourseChapter(order=1, name="课程导学")
            ch_path = vm.ensure_chapter_dir(paths, ch)
            assert ch_path.exists()
            assert "01_课程导学" in str(ch_path)

    def test_video_note_path(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            vm = VaultManager(Path(tmpdir))
            paths = vm.ensure_course_structure(SAMPLE_MANIFEST)
            ch = CourseChapter(order=1, name="课程导学")
            ch_path = vm.ensure_chapter_dir(paths, ch)
            note_path = vm.video_note_path(ch_path, order=1, title="课程日程指南")
            assert note_path.name.startswith("01")
            assert "课程日程指南" in note_path.name
            assert note_path.suffix == ".md"

    def test_list_existing_files(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            vm = VaultManager(Path(tmpdir))
            paths = vm.ensure_course_structure(SAMPLE_MANIFEST)
            ch = CourseChapter(order=1, name="课程导学")
            ch_path = vm.ensure_chapter_dir(paths, ch)
            # Create a test file
            (ch_path / "01_test.md").write_text("test")
            existing = vm.list_existing_video_files(ch_path)
            assert "01_test.md" in existing


class TestNoteWriter:
    def test_write_video_note(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            vm = VaultManager(Path(tmpdir))
            paths = vm.ensure_course_structure(SAMPLE_MANIFEST)
            ch_path = vm.ensure_chapter_dir(paths, CourseChapter(order=1, name="课程导学"))
            writer = NoteWriter(vm, dry_run=False)
            file_path = writer.write_video_note(
                chapter_path=ch_path,
                order=1,
                title="计算机的发展",
                bvid="BVxxxx",
                cid=12345,
                url="https://www.bilibili.com/video/BVxxxx?p=1",
                duration=420,
                course="计算机组成原理",
                subject="408",
                collection="王道考研",
                chapter="第1章",
            )
            assert file_path is not None
            assert file_path.exists()
            content = file_path.read_text(encoding="utf-8")
            assert "计算机的发展" in content
            assert "video-note" in content
            assert "BVxxxx" in content
            assert "考研" in content
            # Check all 10 sections exist
            assert "## 1. 本节定位" in content
            assert "## 2. 知识脉络" in content
            assert "## 6. 思维导图" in content
            assert "## 8. 闪卡" in content
            assert "## 10. 关联笔记" in content
            assert "```mermaid" in content

    def test_write_video_note_dry_run(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            vm = VaultManager(Path(tmpdir))
            paths = vm.ensure_course_structure(SAMPLE_MANIFEST)
            ch_path = vm.ensure_chapter_dir(paths, CourseChapter(order=1, name="课程导学"))
            writer = NoteWriter(vm, dry_run=True)
            file_path = writer.write_video_note(
                chapter_path=ch_path,
                order=1,
                title="测试视频",
            )
            assert file_path is None
            # No files should have been created in chapter dir
            md_files = list(ch_path.glob("*.md"))
            assert len(md_files) == 0

    def test_write_overview_pages(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            vm = VaultManager(Path(tmpdir))
            paths = vm.ensure_course_structure(SAMPLE_MANIFEST)
            writer = NoteWriter(vm, dry_run=False)
            written = writer.write_overview_pages(paths, SAMPLE_MANIFEST)
            assert len(written) == 6
            for p in written:
                assert "(待生成)" in p.read_text(encoding="utf-8") or "待生成" in p.read_text(encoding="utf-8")

    def test_write_all_video_notes(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            vm = VaultManager(Path(tmpdir))
            paths = vm.ensure_course_structure(SAMPLE_MANIFEST)
            writer = NoteWriter(vm, dry_run=False)
            written = writer.write_all_video_notes(SAMPLE_MANIFEST, paths)
            assert len(written) == 2

    def test_skip_existing(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            vm = VaultManager(Path(tmpdir))
            paths = vm.ensure_course_structure(SAMPLE_MANIFEST)
            writer = NoteWriter(vm, dry_run=False)

            # First write
            writer.write_all_video_notes(SAMPLE_MANIFEST, paths)

            # Second write with skip_existing
            written2 = writer.write_all_video_notes(SAMPLE_MANIFEST, paths, skip_existing=True)
            assert len(written2) == 0  # All should be skipped


class TestTemplates:
    def test_render_video_note_minimal(self):
        result = render_video_note(title="测试视频")
        assert "# 测试视频" in result
        assert "type: video-note" in result
        assert "待生成" in result

    def test_render_video_note_full(self):
        result = render_video_note(
            title="计组概述",
            course="计算机组成原理",
            subject="408",
            collection="王道考研",
            chapter="第1章",
            bvid="BVxxxx",
            cid=123,
            url="https://example.com",
            duration=600,
            one_sentence_summary="本节介绍计算机组成原理基本概念",
            knowledge_outline=["计算机发展", "冯诺依曼结构"],
            core_concepts=["冯诺依曼结构", "存储程序"],
            exam_points=[{"point": "冯诺依曼结构特点", "importance": "★★★★★", "common_question": "简述冯诺依曼结构", "keywords": ["冯诺依曼", "存储程序"]}],
            confusing_points=[{"concept_a": "冯诺依曼结构", "concept_b": "哈佛结构", "difference": "程序和数据存储方式不同"}],
            recitable_summary="计算机组成原理是研究计算机硬件系统的学科",
            flashcards=[{"question": "什么是冯诺依曼结构?", "answer": "存储程序的思想"}],
            mermaid_mindmap="mindmap\n  root((计组))",
            timeline=[{"time": "00:00", "content": "课程引入"}],
            related_concepts=["操作系统", "计算机网络"],
        )
        assert "## 1. 本节定位" in result
        assert "本节介绍计算机组成原理基本概念" in result
        assert "冯诺依曼结构" in result
        assert "★★★★★" in result
        assert "存储程序" in result
        assert "## 6. 思维导图" in result
        assert "## 8. 闪卡" in result
        assert "[[操作系统]]" in result

    def test_render_course_overview(self):
        result = render_course_overview(
            course_title="计算机组成原理",
            subject="408",
            course="计组",
            uploader="王道",
            source_url="https://example.com",
            chapters=[
                {"name": "第1章", "videos": [{"title": "概述"}, {"title": "发展"}]},
                {"name": "第2章", "videos": [{"title": "数据"}]},
            ],
            video_count=3,
        )
        assert "type: course-overview" in result
        assert "计算机组成原理" in result
        assert "第1章" in result
        assert "2 个视频" in result
        assert "3" in result  # video_count

    def test_render_knowledge_map(self):
        result = render_knowledge_map("计组", subject="408", course="计组")
        assert "type: knowledge-map" in result
        assert "知识图谱" in result
        assert "```mermaid" in result

    def test_render_exam_points_page(self):
        result = render_exam_points_page("计组")
        assert "type: exam-points" in result
        assert "高频考点" in result

    def test_render_review_plan(self):
        result = render_review_plan("计组")
        assert "type: review-plan" in result
        assert "复习路线" in result

    def test_render_error_collection(self):
        result = render_error_collection("计组")
        assert "type: error-collection" in result
        assert "错题" in result

    def test_render_flashcards_summary(self):
        result = render_flashcards_summary("计组")
        assert "type: flashcards" in result
        assert "闪卡" in result
