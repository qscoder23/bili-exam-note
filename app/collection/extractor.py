from __future__ import annotations

import json
import logging
import subprocess
import tempfile
from pathlib import Path

from app.bilibili.models import ParsedBiliUrl, LinkType
from app.bilibili.metadata import fetch_video_info
from app.collection.chapter_builder import infer_chapter_from_title, build_chapters
from app.collection.models import CourseManifest, CourseVideo, CourseChapter
from app.config import settings
from app.errors import BiliMetadataError

logger = logging.getLogger(__name__)


def extract_manifest(parsed: ParsedBiliUrl, link_type: LinkType) -> CourseManifest:
    """Extract a full CourseManifest from a B站 URL.

    Strategy:
    1. Use B站 API for basic video/page metadata
    2. Use yt-dlp for collection/playlist resolution
    3. Infer chapters from video titles
    """
    if not parsed.bvid:
        raise BiliMetadataError("Cannot extract manifest without BVID")

    if link_type == LinkType.UNKNOWN:
        # Auto-detect: try B站 API, which tells us if it's multi-page
        link_type = LinkType.SINGLE_VIDEO

    if link_type in (LinkType.SINGLE_VIDEO, LinkType.MULTI_PAGE_VIDEO):
        return _extract_from_bvid(parsed)
    elif link_type == LinkType.COLLECTION:
        return _extract_collection(parsed)
    else:
        raise BiliMetadataError(f"Unsupported link type: {link_type}")


def _extract_from_bvid(parsed: ParsedBiliUrl) -> CourseManifest:
    """Extract manifest for a single or multi-page BV video."""
    info = fetch_video_info(parsed.bvid)  # type: ignore[arg-type]

    videos: list[CourseVideo] = []
    for page_info in info.pages:
        page_url = f"{parsed.normalized_url}?p={page_info.page}"
        title = page_info.title or f"P{page_info.page}"
        chapter = infer_chapter_from_title(title)

        videos.append(
            CourseVideo(
                order=page_info.page,
                chapter=chapter,
                title=title,
                bvid=info.bvid,
                aid=info.aid,
                cid=page_info.cid,
                page=page_info.page,
                duration=page_info.duration,
                url=page_url,
                uploader=info.uploader,
            )
        )

    chapters = build_chapters(videos)

    return CourseManifest(
        course_title=info.title,
        source_url=parsed.original_url,
        platform="bilibili",
        uploader=info.uploader,
        videos=videos,
        chapters=chapters,
    )


def _extract_collection(parsed: ParsedBiliUrl) -> CourseManifest:
    """Extract manifest for a B站 collection using yt-dlp."""
    try:
        return _extract_via_ytdlp(parsed.original_url)
    except Exception as exc:
        logger.warning(f"yt-dlp extraction failed: {exc}, falling back to BV extraction")
        return _extract_from_bvid(parsed)


def _extract_via_ytdlp(url: str) -> CourseManifest:
    """Use yt-dlp to extract playlist/collection metadata."""
    cmd = [
        "yt-dlp",
        "--flat-playlist",
        "--dump-json",
        "--no-download",
        "--no-warnings",
        url,
    ]

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=120,
            encoding="utf-8",
        )
    except FileNotFoundError:
        raise BiliMetadataError("yt-dlp not found. Install with: pip install yt-dlp")
    except subprocess.TimeoutExpired:
        raise BiliMetadataError("yt-dlp timed out after 120 seconds")

    if result.returncode != 0 and not result.stdout.strip():
        raise BiliMetadataError(f"yt-dlp failed: {result.stderr}")

    videos: list[CourseVideo] = []
    course_title = ""
    uploader = ""
    source_url = url
    order = 0

    for line in result.stdout.strip().split("\n"):
        if not line:
            continue
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue

        order += 1
        if not course_title:
            # Use playlist title or first video title
            course_title = entry.get("playlist_title") or entry.get("title", "未知课程")
        if not uploader:
            uploader = entry.get("uploader") or entry.get("channel", "")

        title = entry.get("title", f"视频 {order}")
        webpage_url = entry.get("webpage_url") or entry.get("url", "")
        duration = entry.get("duration") or 0
        chapter = infer_chapter_from_title(title)

        # Extract bvid from URL
        import re
        bvid = None
        if webpage_url:
            bv_match = re.search(r"BV[0-9A-Za-z]{10}", webpage_url)
            if bv_match:
                bvid = bv_match.group(0)

        videos.append(
            CourseVideo(
                order=order,
                chapter=chapter,
                title=title,
                bvid=bvid,
                duration=duration,
                url=webpage_url or source_url,
                uploader=uploader,
            )
        )

    if not videos:
        raise BiliMetadataError("yt-dlp returned no video entries")

    chapters = build_chapters(videos)

    return CourseManifest(
        course_title=course_title or "未知课程",
        source_url=source_url,
        platform="bilibili",
        uploader=uploader,
        videos=videos,
        chapters=chapters,
    )
