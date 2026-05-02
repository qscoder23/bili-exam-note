from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def validate_title_match(video_title: str, note_title: str) -> tuple[bool, float]:
    """Check if note title is related to video title using character bigram overlap.

    Returns (passes, score) where score is 0.0-1.0 overlap ratio.
    """
    if not video_title or not note_title:
        return True, 1.0

    def bigrams(s: str) -> set[str]:
        return {s[i : i + 2] for i in range(len(s) - 1)}

    v_bigrams = bigrams(video_title)
    n_bigrams = bigrams(note_title)

    if not v_bigrams or not n_bigrams:
        return True, 1.0

    overlap = len(v_bigrams & n_bigrams)
    score = overlap / max(len(v_bigrams), 1)
    passes = score >= 0.05
    return passes, score


def validate_section_content(note_markdown: str) -> tuple[bool, list[str]]:
    """Check all sections have non-empty, non-placeholder content.

    Returns (passes, empty_sections).
    """
    placeholders = ("_（待生成）_", "_无_", "_（待生成", "mindmap\\n  root((待生成))")
    sections = [
        ("1. 本节定位", "## 1. 本节定位"),
        ("2. 知识脉络", "## 2. 知识脉络"),
        ("3. 核心概念", "## 3. 核心概念"),
        ("4. 高频考点", "## 4. 高频考点"),
        ("5. 易混点", "## 5. 易混点"),
        ("6. 思维导图", "## 6. 思维导图"),
        ("7. 背诵版", "## 7. 背诵版"),
        ("8. 闪卡", "## 8. 闪卡"),
    ]

    empty: list[str] = []
    for name, marker in sections:
        idx = note_markdown.find(marker)
        if idx == -1:
            empty.append(name)
            continue
        next_section = note_markdown.find("\n## ", idx + len(marker))
        content = note_markdown[idx + len(marker) : next_section].strip() if next_section != -1 else note_markdown[idx + len(marker) :].strip()
        has_content = len(content) > 50
        is_placeholder = any(p in content for p in placeholders)
        if not has_content or is_placeholder:
            empty.append(name)

    return len(empty) == 0, empty
