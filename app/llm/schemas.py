from __future__ import annotations

from pydantic import BaseModel, Field


class ExamPoint(BaseModel):
    point: str
    importance: str
    common_question: str
    keywords: list[str]


class ConfusingPoint(BaseModel):
    concept_a: str
    concept_b: str
    difference: str


class Flashcard(BaseModel):
    question: str
    answer: str


class TimelineItem(BaseModel):
    time: str
    content: str


class StructuredVideoNote(BaseModel):
    title: str
    one_sentence_summary: str
    knowledge_outline: list[str]
    core_concepts: list[str]
    exam_points: list[ExamPoint]
    confusing_points: list[ConfusingPoint]
    recitable_summary: str
    flashcards: list[Flashcard]
    timeline: list[TimelineItem]
    related_concepts: list[str]
    mermaid_mindmap: str
