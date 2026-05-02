from __future__ import annotations

from pathlib import Path

_PROMPTS_DIR = Path(__file__).parent.parent.parent / "prompts"

_CACHE: dict[str, str] = {}


def load_prompt(name: str, **variables: str) -> str:
    """Load a prompt template from prompts/ and substitute variables.

    Args:
        name: Prompt file name without .md extension (e.g. 'chunk_summary')
        **variables: Key-value pairs for {{variable}} substitution

    Returns:
        Rendered prompt string.
    """
    if name not in _CACHE:
        prompt_path = _PROMPTS_DIR / f"{name}.md"
        if not prompt_path.exists():
            raise FileNotFoundError(f"Prompt file not found: {prompt_path}")
        _CACHE[name] = prompt_path.read_text(encoding="utf-8")

    template = _CACHE[name]
    for key, value in variables.items():
        placeholder = f"{{{{{key}}}}}"
        template = template.replace(placeholder, value)

    return template


def build_chunk_summary_messages(transcript_chunk: str, subject: str = "") -> list[dict]:
    prompt = load_prompt("chunk_summary", transcript_chunk=transcript_chunk)
    system = f"你是考研{subject}课程内容整理助手。请输出严格JSON。" if subject else "你是考研课程内容整理助手。请输出严格JSON。"
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": prompt},
    ]


def build_final_note_messages(chunk_summaries: str, subject: str = "") -> list[dict]:
    prompt = load_prompt("final_video_note", chunk_summaries=chunk_summaries)
    system = f"你是考研{subject}笔记整理专家。请输出严格JSON，不做额外解释。" if subject else "你是考研笔记整理专家。请输出严格JSON，不做额外解释。"
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": prompt},
    ]


def build_single_video_messages(transcript: str, subject: str = "") -> list[dict]:
    prompt = load_prompt("single_video_note", transcript=transcript)
    system = f"你是考研{subject}笔记整理专家。请输出严格JSON。" if subject else "你是考研笔记整理专家。请输出严格JSON。"
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": prompt},
    ]


def build_collection_overview_messages(video_notes: str, subject: str = "") -> list[dict]:
    prompt = load_prompt("collection_overview", video_notes=video_notes)
    system = f"你是考研{subject}课程规划专家。" if subject else "你是考研课程规划专家。"
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": prompt},
    ]


def build_exam_points_summary_messages(video_notes: str, subject: str = "") -> list[dict]:
    prompt = load_prompt("exam_points_summary", video_notes=video_notes)
    system = f"你是考研{subject}命题分析助手。" if subject else "你是考研命题分析助手。"
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": prompt},
    ]


def build_course_mindmap_messages(video_notes: str, subject: str = "") -> list[dict]:
    prompt = load_prompt("course_mindmap", video_notes=video_notes)
    system = f"你是考研{subject}知识图谱构建专家。" if subject else "你是知识图谱构建专家。"
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": prompt},
    ]


def build_flashcards_summary_messages(video_notes: str, subject: str = "") -> list[dict]:
    prompt = load_prompt("flashcards", video_notes=video_notes)
    system = f"你是考研{subject}闪卡制作助手。" if subject else "你是考研闪卡制作助手。"
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": prompt},
    ]


def build_concept_cards_messages(video_notes: str, subject: str = "") -> list[dict]:
    prompt = load_prompt("concept_cards", video_notes=video_notes)
    system = f"你是考研{subject}概念整理助手。" if subject else "你是考研概念整理助手。"
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": prompt},
    ]
