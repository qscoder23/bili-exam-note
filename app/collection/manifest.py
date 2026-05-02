from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from app.collection.models import CourseManifest, CourseVideo, CourseChapter


def _manifest_to_dict(manifest: CourseManifest) -> dict[str, Any]:
    data: dict[str, Any] = {
        "course_title": manifest.course_title,
        "source_url": manifest.source_url,
        "platform": manifest.platform,
    }
    if manifest.subject:
        data["subject"] = manifest.subject
    if manifest.course:
        data["course"] = manifest.course
    if manifest.uploader:
        data["uploader"] = manifest.uploader

    # Videos
    if manifest.videos:
        data["videos"] = [
            _video_to_dict(v) for v in manifest.videos
        ]

    # Chapters
    if manifest.chapters:
        data["chapters"] = [
            _chapter_to_dict(c) for c in manifest.chapters
        ]

    return data


def _video_to_dict(video: CourseVideo) -> dict[str, Any]:
    d: dict[str, Any] = {
        "order": video.order,
        "chapter": video.chapter,
        "title": video.title,
        "url": video.url,
    }
    if video.section:
        d["section"] = video.section
    if video.bvid:
        d["bvid"] = video.bvid
    if video.aid:
        d["aid"] = video.aid
    if video.cid:
        d["cid"] = video.cid
    if video.page:
        d["page"] = video.page
    if video.duration:
        d["duration"] = video.duration
    if video.uploader:
        d["uploader"] = video.uploader
    return d


def _chapter_to_dict(chapter: CourseChapter) -> dict[str, Any]:
    d: dict[str, Any] = {
        "order": chapter.order,
        "name": chapter.name,
    }
    if chapter.videos:
        d["videos"] = [_video_to_dict(v) for v in chapter.videos]
    return d


def _dict_to_manifest(data: dict[str, Any]) -> CourseManifest:
    videos: list[CourseVideo] = []
    for v_data in data.get("videos", []):
        videos.append(CourseVideo(**v_data))

    chapters: list[CourseChapter] = []
    for c_data in data.get("chapters", []):
        c_videos: list[CourseVideo] = []
        for v_data in c_data.get("videos", []):
            c_videos.append(CourseVideo(**v_data))
        chapters.append(
            CourseChapter(
                order=c_data["order"],
                name=c_data["name"],
                videos=c_videos,
            )
        )

    return CourseManifest(
        course_title=data["course_title"],
        source_url=data["source_url"],
        platform=data.get("platform", "bilibili"),
        subject=data.get("subject"),
        course=data.get("course"),
        uploader=data.get("uploader"),
        videos=videos,
        chapters=chapters,
    )


def save_manifest(manifest: CourseManifest, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = _manifest_to_dict(manifest)
    with open(path, "w", encoding="utf-8") as f:
        yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False, default_flow_style=False)


def load_manifest(path: Path) -> CourseManifest:
    if not path.exists():
        raise FileNotFoundError(f"Manifest file not found: {path}")
    with open(path, "r", encoding="utf-8") as f:
        try:
            data = yaml.safe_load(f)
        except yaml.YAMLError as exc:
            raise ValueError(f"Invalid manifest YAML: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"Invalid manifest YAML: expected a mapping, got {type(data).__name__}")
    return _dict_to_manifest(data)
