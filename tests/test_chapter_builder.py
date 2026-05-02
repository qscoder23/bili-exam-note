from app.collection.chapter_builder import (
    infer_chapter_from_title,
    build_chapters,
    ChapterRule,
    ChapterRulesConfig,
)
from app.collection.models import CourseVideo


class TestInferChapterFromTitle:
    def test_numbered_title_1_0(self):
        assert infer_chapter_from_title("1.0 你好，我是计算机组成原理") == "第1章"

    def test_numbered_title_1_1(self):
        assert infer_chapter_from_title("1.1 计算机的发展") == "第1章"

    def test_numbered_title_2_1(self):
        assert infer_chapter_from_title("2.1 数据的表示") == "第2章"

    def test_numbered_title_1_2_1(self):
        assert infer_chapter_from_title("1.2.1 计算机硬件的基本组成") == "第1章"

    def test_chinese_chapter_prefix(self):
        assert infer_chapter_from_title("第1章 计算机系统概述") == "第1章"

    def test_chinese_full_chapter_prefix(self):
        assert infer_chapter_from_title("第一章 绪论") == "第一章"

    def test_p_prefix(self):
        assert infer_chapter_from_title("P1 课程导学") == "P1"
        assert infer_chapter_from_title("P12 内容") == "P12"

    def test_unrecognized_fallback(self):
        assert infer_chapter_from_title("随便聊聊") == "未分类"

    def test_empty_title(self):
        assert infer_chapter_from_title("") == "未分类"


class TestBuildChapters:
    def test_groups_videos_by_chapter(self):
        videos = [
            CourseVideo(order=1, chapter="第1章", title="1.0 导学", url="https://bilibili.com/video/BVxx?p=1"),
            CourseVideo(order=2, chapter="第1章", title="1.1 概述", url="https://bilibili.com/video/BVxx?p=2"),
            CourseVideo(order=3, chapter="第2章", title="2.1 运算", url="https://bilibili.com/video/BVxx?p=3"),
        ]
        chapters = build_chapters(videos)
        assert len(chapters) == 2
        assert chapters[0].name == "第1章"
        assert len(chapters[0].videos) == 2
        assert chapters[1].name == "第2章"
        assert len(chapters[1].videos) == 1

    def test_user_rules_override_auto_inference(self):
        rules = ChapterRulesConfig(
            chapters=[
                ChapterRule(name="课程导学", match=["导学", "hello"]),
                ChapterRule(name="计算机基础", match=["计算机"]),
            ]
        )
        title = "1.1 计算机的发展"
        result = infer_chapter_from_title(title, rules)
        assert result == "计算机基础"

    def test_user_rules_no_match_falls_back_to_auto(self):
        rules = ChapterRulesConfig(
            chapters=[ChapterRule(name="特殊章节", match=["特殊"])]
        )
        title = "2.3 浮点数运算"
        result = infer_chapter_from_title(title, rules)
        assert result == "第2章"
