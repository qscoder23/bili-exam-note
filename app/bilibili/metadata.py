from __future__ import annotations

import logging
import time
from dataclasses import dataclass

import httpx

from app.config import settings
from app.errors import BiliMetadataError

logger = logging.getLogger(__name__)

BILI_VIDEO_INFO_API = "https://api.bilibili.com/x/web-interface/view"


@dataclass
class VideoPageInfo:
    cid: int
    page: int
    title: str
    duration: int  # seconds


@dataclass
class VideoInfo:
    bvid: str
    aid: int
    title: str
    uploader: str
    pages: list[VideoPageInfo]
    total_duration: int


def fetch_video_info(bvid: str) -> VideoInfo:
    """Fetch video metadata from B站 API."""
    headers: dict[str, str] = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Referer": f"https://www.bilibili.com/video/{bvid}",
    }
    if settings.bilibili_cookie:
        headers["Cookie"] = settings.bilibili_cookie

    url = f"{BILI_VIDEO_INFO_API}?bvid={bvid}"

    last_exc = None
    for attempt in range(settings.bilibili_max_retries):
        try:
            response = httpx.get(
                url, headers=headers, timeout=30, follow_redirects=True
            )
            response.raise_for_status()
            data = response.json()

            if data.get("code") != 0:
                raise BiliMetadataError(
                    f"B站 API error: code={data.get('code')}, message={data.get('message')}"
                )

            video_data = data["data"]
            pages = []
            for p in video_data.get("pages", []):
                pages.append(
                    VideoPageInfo(
                        cid=p["cid"],
                        page=p["page"],
                        title=p["part"],
                        duration=p["duration"],
                    )
                )

            return VideoInfo(
                bvid=bvid,
                aid=video_data["aid"],
                title=video_data["title"],
                uploader=video_data.get("owner", {}).get("name", "未知"),
                pages=pages,
                total_duration=video_data.get("duration", 0),
            )

        except httpx.HTTPError as exc:
            last_exc = exc
            logger.warning(f"B站 API request failed (attempt {attempt + 1}): {exc}")
            if attempt < settings.bilibili_max_retries - 1:
                time.sleep(settings.bilibili_request_interval_seconds)

    raise BiliMetadataError(
        f"Failed to fetch video info for {bvid} after {settings.bilibili_max_retries} attempts"
    ) from last_exc
