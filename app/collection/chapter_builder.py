from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.collection.models import CourseVideo, CourseChapter

_NUMBERED_PATTERN = re.compile(r"^(\d+)\.\d+")
_CHINESE_CHAPTER_PATTERN = re.compile(r"^(第\d+章)")
_CHINESE_FULL_CHAPTER_PATTERN = re.compile(r"^(第[一二三四五六七八九十]+章)")
_P_PREFIX_PATTERN = re.compile(r"^(P\d+)")


@dataclass
class ChapterRule:
    name: str
    match: list[str] = field(default_factory=list)


@dataclass
class ChapterRulesConfig:
    chapters: list[ChapterRule] = field(default_factory=list)


def infer_chapter_from_title(
    title: str, rules: ChapterRulesConfig | None = None
) -> str:
    if not title or not title.strip():
        return "未分类"

    # 1. User rules have highest priority
    if rules:
        for rule in rules.chapters:
            for pattern in rule.match:
                if pattern in title:
                    return rule.name

    # 2. Auto-inference from title patterns
    title_stripped = title.strip()

    # "第一章 绪论"
    m = _CHINESE_FULL_CHAPTER_PATTERN.match(title_stripped)
    if m:
        return m.group(1)

    # "第1章 计算机系统概述"
    m = _CHINESE_CHAPTER_PATTERN.match(title_stripped)
    if m:
        return m.group(1)

    # "1.0", "1.1", "2.3.1" → "第1章", "第2章"
    m = _NUMBERED_PATTERN.match(title_stripped)
    if m:
        return f"第{m.group(1)}章"

    # "P1", "P12"
    m = _P_PREFIX_PATTERN.match(title_stripped)
    if m:
        return m.group(1)

    return "未分类"


def build_chapters(videos: list[CourseVideo]) -> list[CourseChapter]:
    grouped: dict[str, list[CourseVideo]] = {}
    chapter_order: dict[str, int] = {}
    order_counter = 1

    for video in videos:
        chapter_name = video.chapter
        if chapter_name not in grouped:
            grouped[chapter_name] = []
            chapter_order[chapter_name] = order_counter
            order_counter += 1
        grouped[chapter_name].append(video)

    chapters: list[CourseChapter] = []
    for name, vids in grouped.items():
        chapters.append(
            CourseChapter(
                order=chapter_order[name],
                name=name,
                videos=vids,
            )
        )
    chapters.sort(key=lambda c: c.order)
    return chapters
