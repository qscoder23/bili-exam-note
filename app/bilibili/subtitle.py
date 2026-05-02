from __future__ import annotations

import json
import logging
import time
from enum import Enum

import httpx

from app.config import settings
from app.errors import SubtitleNotFoundError
from app.transcript.models import TranscriptSegment

logger = logging.getLogger(__name__)

BILI_PLAYER_API = "https://api.bilibili.com/x/player/v2"


class SubtitleSource(str, Enum):
    HUMAN_CC = "human_cc"
    AI_CC = "ai_cc"
    ASR = "asr"


def fetch_subtitle(bvid: str, cid: int) -> tuple[list[TranscriptSegment], SubtitleSource]:
    """Fetch subtitles for a video from B站 API.

    Priority: human Chinese CC > AI Chinese CC > other Chinese tracks.

    Returns (segments, source).
    """
    headers: dict[str, str] = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Referer": f"https://www.bilibili.com/video/{bvid}",
    }
    if settings.bilibili_cookie:
        headers["Cookie"] = settings.bilibili_cookie

    player_data = _fetch_player_data(bvid, cid, headers)
    subtitles = player_data.get("subtitle", {}).get("subtitles", [])

    if not subtitles:
        raise SubtitleNotFoundError(f"No subtitles found for BV{bvid} cid={cid}")

    # Priority selection
    selected = _select_best_subtitle(subtitles)

    # Download and parse
    subtitle_url = selected["subtitle_url"]
    if subtitle_url.startswith("//"):
        subtitle_url = "https:" + subtitle_url

    segments = _download_and_parse_subtitle(subtitle_url, headers)

    source = SubtitleSource.HUMAN_CC if selected.get("lan_doc") and "人工" in str(selected.get("lan_doc")) else SubtitleSource.AI_CC
    return segments, source


def _fetch_player_data(bvid: str, cid: int, headers: dict) -> dict:
    url = f"{BILI_PLAYER_API}?bvid={bvid}&cid={cid}"

    last_exc = None
    for attempt in range(settings.bilibili_max_retries):
        try:
            response = httpx.get(url, headers=headers, timeout=30)
            response.raise_for_status()
            data = response.json()
            if data.get("code") != 0:
                raise SubtitleNotFoundError(
                    f"B站 player API error: code={data.get('code')}"
                )
            return data.get("data", {})
        except httpx.HTTPError as exc:
            last_exc = exc
            logger.warning(f"Subtitle fetch failed (attempt {attempt + 1}): {exc}")
            if attempt < settings.bilibili_max_retries - 1:
                time.sleep(settings.bilibili_request_interval_seconds)

    raise SubtitleNotFoundError(
        f"Failed to fetch player data after {settings.bilibili_max_retries} attempts"
    ) from last_exc


def _select_best_subtitle(subtitles: list[dict]) -> dict:
    """Select the best subtitle track based on priority rules."""
    # Priority 1: Human Chinese CC (人工字幕)
    for sub in subtitles:
        lan_doc = str(sub.get("lan_doc", ""))
        if "中文" in lan_doc and "人工" in lan_doc:
            return sub

    # Priority 2: AI Chinese CC (中文 AI 字幕)
    for sub in subtitles:
        lan_doc = str(sub.get("lan_doc", ""))
        if "中文" in lan_doc:
            return sub

    # Priority 3: Any track with Chinese language code
    for sub in subtitles:
        lan = sub.get("lan", "")
        if lan in ("zh-CN", "zh-Hans", "zh", "chi"):
            return sub

    # Fallback: first available
    if subtitles:
        return subtitles[0]

    raise SubtitleNotFoundError("No usable subtitle track found")


def _download_and_parse_subtitle(url: str, headers: dict) -> list[TranscriptSegment]:
    response = httpx.get(url, headers=headers, timeout=30)
    response.raise_for_status()
    data = response.json()

    segments: list[TranscriptSegment] = []
    for item in data.get("body", []):
        segments.append(
            TranscriptSegment(
                start=item["from"],
                end=item["to"],
                text=item["content"],
            )
        )

    return segments
