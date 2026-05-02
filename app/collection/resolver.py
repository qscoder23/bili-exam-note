from urllib.parse import urlparse

from app.bilibili.models import LinkType


def resolve_link_type(url: str) -> LinkType:
    """Determine the type of Bilibili link from its URL structure."""
    parsed = urlparse(url)
    host = parsed.hostname or ""

    if host in ("b23.tv",):
        # b23.tv could resolve to any type; mark as unknown until resolved
        return LinkType.UNKNOWN

    path = parsed.path

    # Collection URLs: /list/... paths
    if "/list/" in path:
        return LinkType.COLLECTION

    # BV link — needs metadata to distinguish single vs multi-page vs collection
    if "/video/BV" in path:
        return LinkType.UNKNOWN

    return LinkType.UNKNOWN
