from __future__ import annotations

import hashlib
import logging
import re
import time
import urllib.parse

import httpx

from app.config import settings
from app.errors import BiliMetadataError

logger = logging.getLogger(__name__)


BILI_NAV_API = "https://api.bilibili.com/x/web-interface/nav"

_wbi_keys_cache: tuple[str, str] | None = None
_wbi_keys_ts: float = 0


def _fetch_wbi_keys() -> tuple[str, str]:
    """Fetch img_key and sub_key from B站 nav API, cached for TTL."""
    global _wbi_keys_cache, _wbi_keys_ts

    now = time.time()
    ttl = settings.bilibili_wbi_cache_ttl
    if _wbi_keys_cache and (now - _wbi_keys_ts) < ttl:
        return _wbi_keys_cache

    headers = _build_base_headers()
    for attempt in range(settings.bilibili_max_retries):
        try:
            resp = httpx.get(BILI_NAV_API, headers=headers, timeout=15)
            resp.raise_for_status()
            data = resp.json()
            wbi_img = data.get("data", {}).get("wbi_img", {})
            img_url = wbi_img.get("img_url", "")
            sub_url = wbi_img.get("sub_url", "")

            if not img_url or not sub_url:
                raise BiliMetadataError(
                    "WBI keys not found in nav response — B站 API may have changed"
                )

            def _extract_key(url: str) -> str:
                filename = url.rsplit("/", 1)[-1]
                return filename.rsplit(".", 1)[0]

            img_key = _extract_key(img_url)
            sub_key = _extract_key(sub_url)

            _wbi_keys_cache = (img_key, sub_key)
            _wbi_keys_ts = now
            return _wbi_keys_cache

        except httpx.HTTPError as exc:
            logger.warning(f"WBI key fetch failed (attempt {attempt + 1}): {exc}")
            if attempt < settings.bilibili_max_retries - 1:
                time.sleep(settings.bilibili_request_interval_seconds)

    raise BiliMetadataError(
        f"Failed to fetch WBI keys after {settings.bilibili_max_retries} attempts"
    )


def get_mixinkey() -> str:
    img_key, sub_key = _fetch_wbi_keys()
    return img_key[:16] + sub_key[:16]


def sign_params(params: dict[str, object]) -> dict[str, str]:
    """Sign query parameters with WBI (w_rid + wts)."""
    mixin = get_mixinkey()
    wts = int(time.time())

    all_params = {k: str(v) for k, v in params.items()}
    all_params["wts"] = str(wts)

    sorted_keys = sorted(all_params.keys())
    parts: list[str] = []
    for k in sorted_keys:
        parts.append(f"{k}={urllib.parse.quote(all_params[k], safe='')}")

    param_str = "&".join(parts)
    w_rid = hashlib.md5((param_str + mixin).encode()).hexdigest()

    all_params["w_rid"] = w_rid
    return all_params


def _build_base_headers() -> dict[str, str]:
    ua = settings.bilibili_user_agent or (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    )
    headers: dict[str, str] = {
        "User-Agent": ua,
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    }
    if settings.bilibili_cookie:
        headers["Cookie"] = settings.bilibili_cookie
    return headers


def build_signed_headers(referer_bvid: str = "") -> dict[str, str]:
    """Build request headers with anti-scraping fields."""
    headers = _build_base_headers()
    headers["Referer"] = (
        f"https://www.bilibili.com/video/{referer_bvid}"
        if referer_bvid
        else "https://www.bilibili.com/"
    )
    headers["Origin"] = "https://www.bilibili.com"
    return headers


def parse_cookie_pairs(cookie_str: str) -> list[tuple[str, str]]:
    """Split a cookie header string into (name, value) pairs.

    Handles both "; " and ";" separators.
    """
    pairs: list[tuple[str, str]] = []
    for part in re.split(r"; ?", cookie_str):
        part = part.strip()
        if "=" in part:
            name, value = part.split("=", 1)
            pairs.append((name, value))
    return pairs
