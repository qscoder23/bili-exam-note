from __future__ import annotations

from datetime import datetime, timezone


def render_video_note(
    title: str,
    course: str | None = None,
    subject: str | None = None,
    collection: str | None = None,
    chapter: str | None = None,
    bvid: str | None = None,
    cid: int | None = None,
    url: str | None = None,
    duration: int | None = None,
    one_sentence_summary: str = "",
    knowledge_outline: list[str] | None = None,
    core_concepts: list[str] | None = None,
    exam_points: list[dict] | None = None,
    confusing_points: list[dict] | None = None,
    recitable_summary: str = "",
    flashcards: list[dict] | None = None,
    mermaid_mindmap: str = "",
    timeline: list[dict] | None = None,
    related_concepts: list[str] | None = None,
    created_at: str | None = None,
) -> str:
    """Render a single video note in Obsidian Markdown format."""
    if created_at is None:
        created_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    tags_parts = ["考研"]
    if subject:
        tags_parts.append(subject)
    if course:
        tags_parts.append(course)

    frontmatter = _build_frontmatter(
        type="video-note",
        platform="bilibili",
        course=course or "",
        collection=collection or "",
        chapter=chapter or "",
        bvid=bvid or "",
        cid=str(cid) if cid else "",
        url=url or "",
        duration=str(duration) if duration else "",
        created=created_at,
        tags=tags_parts,
    )

    body = f"""# {title}

## 1. 本节定位

{one_sentence_summary or "_（待生成）_"}

## 2. 知识脉络

{_render_list(knowledge_outline) if knowledge_outline else "_（待生成）_"}

## 3. 核心概念

{_render_core_concepts(core_concepts) if core_concepts else "_（待生成）_"}

## 4. 高频考点

{_render_exam_points(exam_points) if exam_points else "_（待生成）_"}

## 5. 易混点

{_render_confusing_points(confusing_points) if confusing_points else "_（待生成）_"}

## 6. 思维导图

```mermaid
{mermaid_mindmap or "mindmap\\n  root((待生成))"}
```

## 7. 背诵版

{recitable_summary or "_（待生成）_"}

## 8. 闪卡

{_render_flashcards(flashcards) if flashcards else "_（待生成）_"}

## 9. 时间线

{_render_timeline(timeline) if timeline else "_（待生成）_"}

## 10. 关联笔记

{_render_related(related_concepts) if related_concepts else "_（待生成）_"}
"""
    return frontmatter + "\n" + body


def render_course_overview(
    course_title: str,
    subject: str | None = None,
    course: str | None = None,
    uploader: str | None = None,
    source_url: str | None = None,
    chapters: list[dict] | None = None,
    video_count: int = 0,
    created_at: str | None = None,
    knowledge_context: str = "",
    study_recommendations: str = "",
) -> str:
    """Render course overview index page."""
    if created_at is None:
        created_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    tags_parts = ["考研", "课程总览"]
    if subject:
        tags_parts.append(subject)
    if course:
        tags_parts.append(course)

    frontmatter = _build_frontmatter(
        type="course-overview",
        platform="bilibili",
        course=course or "",
        subject=subject or "",
        uploader=uploader or "",
        source_url=source_url or "",
        created=created_at,
        tags=tags_parts,
    )

    chapter_list = ""
    if chapters:
        for ch in chapters:
            chapter_list += f"- **{ch['name']}** ({len(ch.get('videos', []))} 个视频)\n"
    else:
        chapter_list = "_（待生成）_\n"

    knowledge_section = knowledge_context or "_（待生成 — 完成所有视频笔记后自动生成）_"
    study_section = study_recommendations or "_（待生成）_"

    body = f"""# {course_title} — 课程总览

## 基本信息

- **课程名称**：{course_title}
- **科目**：{subject or "未指定"}
- **所属课程**：{course or "未指定"}
- **讲师/UP主**：{uploader or "未知"}
- **来源**：{source_url or ""}
- **视频总数**：{video_count}
- **生成时间**：{created_at}

## 课程目录

{chapter_list}

## 知识脉络

{knowledge_section}

## 学习建议

{study_section}
"""
    return frontmatter + "\n" + body


def render_knowledge_map(
    course_title: str,
    subject: str | None = None,
    course: str | None = None,
    created_at: str | None = None,
    mermaid_mindmap: str = "",
    related_concepts_text: str = "",
) -> str:
    """Render knowledge graph / mindmap page."""
    if created_at is None:
        created_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    frontmatter = _build_frontmatter(
        type="knowledge-map",
        course=course or "",
        subject=subject or "",
        created=created_at,
        tags=["考研", "知识图谱"],
    )

    mindmap_section = mermaid_mindmap or "_（待生成 — 完成所有视频笔记后自动生成）_"
    concepts_section = related_concepts_text or "_（待生成）_"

    body = f"""# {course_title} — 知识图谱

```mermaid
mindmap
  root(({course_title}))
    {mindmap_section}
```

## 相关概念

{concepts_section}
"""
    return frontmatter + "\n" + body


def render_exam_points_page(
    course_title: str,
    subject: str | None = None,
    course: str | None = None,
    created_at: str | None = None,
    exam_points_content: str = "",
) -> str:
    """Render exam points summary page."""
    if created_at is None:
        created_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    frontmatter = _build_frontmatter(
        type="exam-points",
        course=course or "",
        subject=subject or "",
        created=created_at,
        tags=["考研", "高频考点"],
    )

    content_section = exam_points_content or "_（待生成 — 完成所有视频笔记后自动生成）_"

    body = f"""# {course_title} — 高频考点汇总

{content_section}

## 按章节分类

_（待生成）_
"""
    return frontmatter + "\n" + body


def render_review_plan(
    course_title: str,
    subject: str | None = None,
    course: str | None = None,
    created_at: str | None = None,
) -> str:
    """Render review plan page."""
    if created_at is None:
        created_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    frontmatter = _build_frontmatter(
        type="review-plan",
        course=course or "",
        subject=subject or "",
        created=created_at,
        tags=["考研", "复习路线"],
    )

    body = f"""# {course_title} — 复习路线

_（待生成 — 完成所有视频笔记后自动生成）_

## 推荐学习顺序

_（待生成）_

## 重点章节

_（待生成）_

## 薄弱环节提醒

_（待生成）_
"""
    return frontmatter + "\n" + body


def render_error_collection(
    course_title: str,
    subject: str | None = None,
    course: str | None = None,
    created_at: str | None = None,
) -> str:
    """Render mistakes and confusing points page."""
    if created_at is None:
        created_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    frontmatter = _build_frontmatter(
        type="error-collection",
        course=course or "",
        subject=subject or "",
        created=created_at,
        tags=["考研", "错题", "易混点"],
    )

    body = f"""# {course_title} — 错题与易混点

_（待生成 — 完成所有视频笔记后自动生成）_
"""
    return frontmatter + "\n" + body


def render_flashcards_summary(
    course_title: str,
    subject: str | None = None,
    course: str | None = None,
    created_at: str | None = None,
    flashcards_content: str = "",
) -> str:
    """Render flashcards summary page."""
    if created_at is None:
        created_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    frontmatter = _build_frontmatter(
        type="flashcards",
        course=course or "",
        subject=subject or "",
        created=created_at,
        tags=["考研", "闪卡"],
    )

    content_section = flashcards_content or "_（待生成 — 完成所有视频笔记后自动生成）_"

    body = f"""# {course_title} — 闪卡汇总

{content_section}
"""
    return frontmatter + "\n" + body


def _build_frontmatter(**fields: str | list[str]) -> str:
    lines = ["---"]
    for key, value in fields.items():
        if isinstance(value, list):
            lines.append(f"{key}:")
            for item in value:
                lines.append(f"  - {item}")
        elif value:
            lines.append(f"{key}: {value}")
    lines.append("---")
    return "\n".join(lines)


def _render_list(items: list[str]) -> str:
    return "\n".join(f"- {item}" for item in items)


def _render_core_concepts(concepts: list[str]) -> str:
    return "\n".join(f"- [[{c}]]" for c in concepts)


def _render_exam_points(points: list[dict]) -> str:
    if not points:
        return "_无_"
    header = "| 考点 | 重要性 | 常见问法 | 关键词 |\n|---|---|---|---|"
    rows = []
    for p in points:
        rows.append(
            f"| {p.get('point', '')} "
            f"| {p.get('importance', '')} "
            f"| {p.get('common_question', '')} "
            f"| {', '.join(p.get('keywords', []))} |"
        )
    return header + "\n" + "\n".join(rows)


def _render_confusing_points(points: list[dict]) -> str:
    if not points:
        return "_无_"
    lines = []
    for p in points:
        lines.append(f"- **{p.get('concept_a', '')}** vs **{p.get('concept_b', '')}**：{p.get('difference', '')}")
    return "\n".join(lines)


def _render_flashcards(cards: list[dict]) -> str:
    if not cards:
        return "_无_"
    lines = []
    for i, c in enumerate(cards, 1):
        lines.append(f"**Q{i}:** {c.get('question', '')}")
        lines.append(f"**A{i}:** {c.get('answer', '')}")
        lines.append("")
    return "\n".join(lines)


def _render_timeline(items: list[dict]) -> str:
    if not items:
        return "_无_"
    lines = []
    for item in items:
        lines.append(f"- [{item.get('time', '')}] {item.get('content', '')}")
    return "\n".join(lines)


def _render_related(concepts: list[str]) -> str:
    return "\n".join(f"- [[{c}]]" for c in concepts)
