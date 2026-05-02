import tempfile
from pathlib import Path
import pytest
from app.collection.manifest import load_manifest, save_manifest
from app.collection.models import CourseManifest, CourseVideo, CourseChapter


SAMPLE_MANIFEST = CourseManifest(
    course_title="王道考研 计算机组成原理",
    source_url="https://www.bilibili.com/video/BV1ps4y1d73V",
    platform="bilibili",
    subject="408",
    course="计算机组成原理",
    uploader="王道计算机考研",
    videos=[
        CourseVideo(
            order=1,
            chapter="课程导学",
            section="0.1",
            title="课程日程指南",
            bvid="BV1ps4y1d73V",
            cid=111111,
            page=1,
            duration=277,
            url="https://www.bilibili.com/video/BV1ps4y1d73V?p=1",
        ),
        CourseVideo(
            order=2,
            chapter="第1章",
            section="1.0",
            title="你好，我是计算机组成原理",
            bvid="BV1ps4y1d73V",
            cid=222222,
            page=2,
            duration=627,
            url="https://www.bilibili.com/video/BV1ps4y1d73V?p=2",
        ),
    ],
    chapters=[
        CourseChapter(
            order=1,
            name="课程导学",
            videos=[],
        ),
        CourseChapter(
            order=2,
            name="第1章",
            videos=[],
        ),
    ],
)


class TestManifestRoundTrip:
    def test_save_and_load(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "manifest.yaml"
            save_manifest(SAMPLE_MANIFEST, path)
            loaded = load_manifest(path)

            assert loaded.course_title == SAMPLE_MANIFEST.course_title
            assert loaded.source_url == SAMPLE_MANIFEST.source_url
            assert loaded.platform == SAMPLE_MANIFEST.platform
            assert loaded.subject == SAMPLE_MANIFEST.subject
            assert loaded.course == SAMPLE_MANIFEST.course
            assert loaded.uploader == SAMPLE_MANIFEST.uploader
            assert len(loaded.videos) == 2
            assert loaded.videos[0].order == 1
            assert loaded.videos[0].title == "课程日程指南"
            assert loaded.videos[0].bvid == "BV1ps4y1d73V"
            assert len(loaded.chapters) == 2
            assert loaded.chapters[0].name == "课程导学"

    def test_save_creates_parent_dirs(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "subdir" / "manifest.yaml"
            save_manifest(SAMPLE_MANIFEST, path)
            assert path.exists()

    def test_load_nonexistent_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "nonexistent.yaml"
            with pytest.raises(FileNotFoundError):
                load_manifest(path)

    def test_load_invalid_yaml(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "invalid.yaml"
            path.write_text("{{invalid yaml!!!")
            with pytest.raises(ValueError):
                load_manifest(path)

    def test_manifest_excludes_defaults_in_yaml(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "minimal.yaml"
            manifest = CourseManifest(
                course_title="测试课程",
                source_url="https://www.bilibili.com/video/BVxxxx",
            )
            save_manifest(manifest, path)
            content = path.read_text(encoding="utf-8")
            # Default platform should still appear
            assert "bilibili" in content
            assert "测试课程" in content

    def test_manifest_with_chapter_videos(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "manifest.yaml"
            manifest = CourseManifest(
                course_title="测试",
                source_url="https://www.bilibili.com/video/BVxxxx",
                chapters=[
                    CourseChapter(
                        order=1,
                        name="第1章",
                        videos=[
                            CourseVideo(order=1, title="P1", url="https://bilibili.com/video/BVxxxx?p=1")
                        ],
                    )
                ],
            )
            save_manifest(manifest, path)
            loaded = load_manifest(path)
            assert len(loaded.chapters) == 1
            assert len(loaded.chapters[0].videos) == 1
            assert loaded.chapters[0].videos[0].title == "P1"
