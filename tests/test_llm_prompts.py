"""Tests for LLM prompt builders — subject injection (QUAL-03)."""

from __future__ import annotations

from app.llm.prompts import (
    build_chunk_summary_messages,
    build_final_note_messages,
    build_single_video_messages,
)


def test_chunk_summary_messages_with_subject():
    """System prompt includes subject when provided."""
    msgs = build_chunk_summary_messages("test chunk", subject="408 计算机组成原理")
    assert "408 计算机组成原理" in msgs[0]["content"]
    assert "考研" in msgs[0]["content"]


def test_chunk_summary_messages_empty_subject():
    """System prompt omits subject when empty — backward compatible."""
    msgs = build_chunk_summary_messages("test chunk", subject="")
    assert "408" not in msgs[0]["content"]
    assert "你是考研课程内容整理助手" in msgs[0]["content"]


def test_final_note_messages_with_subject():
    """System prompt includes subject when provided."""
    msgs = build_final_note_messages("test summaries", subject="408 计算机组成原理")
    assert "408 计算机组成原理" in msgs[0]["content"]
    assert "笔记整理专家" in msgs[0]["content"]


def test_final_note_messages_empty_subject():
    """System prompt omits subject when empty — backward compatible."""
    msgs = build_final_note_messages("test summaries", subject="")
    assert "408" not in msgs[0]["content"]
    assert "你是考研笔记整理专家" in msgs[0]["content"]


def test_single_video_messages_with_subject():
    """System prompt includes subject when provided."""
    msgs = build_single_video_messages("test transcript", subject="408 计算机组成原理")
    assert "408 计算机组成原理" in msgs[0]["content"]
    assert "笔记整理专家" in msgs[0]["content"]


def test_single_video_messages_empty_subject():
    """System prompt omits subject when empty — backward compatible."""
    msgs = build_single_video_messages("test transcript", subject="")
    assert "408" not in msgs[0]["content"]
    assert "你是考研笔记整理专家" in msgs[0]["content"]


def test_default_subject_is_empty():
    """Calling without subject argument uses empty default."""
    msgs = build_chunk_summary_messages("test chunk")
    assert "408" not in msgs[0]["content"]
