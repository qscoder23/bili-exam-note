import re
from urllib.parse import urlparse, parse_qs

from app.bilibili.models import ParsedBiliUrl
from app.errors import BiliUrlParseError

_BV_PATTERN = re.compile(r"BV[0-9A-Za-z]{10}")
_BILI_VIDEO_HOSTS = {"www.bilibili.com", "bilibili.com"}
_B23_HOST = "b23.tv"


def normalize_bv_url(url: str) -> str:
    """Strip query params and fragments from a BV URL, keeping only the base."""
    parsed = urlparse(url)
    bvid_match = _BV_PATTERN.search(parsed.path)
    if not bvid_match:
        raise BiliUrlParseError(f"Could not extract BVID from URL: {url}")
    bvid = bvid_match.group(0)
    return f"https://www.bilibili.com/video/{bvid}"


def parse_bili_url(url: str) -> ParsedBiliUrl:
    if not url or not url.strip():
        raise BiliUrlParseError("URL is empty")

    url = url.strip()
    original_url = url

    try:
        parsed = urlparse(url)
    except Exception as exc:
        raise BiliUrlParseError(f"Could not parse URL: {url}") from exc

    host = parsed.hostname or ""

    # b23.tv short link — reserved interface
    if host == _B23_HOST:
        return ParsedBiliUrl(
            original_url=original_url,
            normalized_url=url,
            bvid=None,
            page=None,
        )

    # Standard BV link
    if host in _BILI_VIDEO_HOSTS:
        bvid_match = _BV_PATTERN.search(parsed.path)
        if not bvid_match:
            raise BiliUrlParseError(f"No BVID found in URL: {url}")
        bvid = bvid_match.group(0)
        normalized_url = f"https://www.bilibili.com/video/{bvid}"

        # Extract page parameter
        params = parse_qs(parsed.query)
        page_raw = params.get("p") or params.get("P")
        page = None
        if page_raw:
            try:
                page_val = int(page_raw[0])
                page = page_val if page_val > 0 else None
            except (ValueError, IndexError):
                pass

        return ParsedBiliUrl(
            original_url=original_url,
            normalized_url=normalized_url,
            bvid=bvid,
            page=page,
        )

    raise BiliUrlParseError(f"Unrecognized Bilibili URL: {url}")
