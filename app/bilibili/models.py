from enum import Enum

from pydantic import BaseModel


class LinkType(str, Enum):
    SINGLE_VIDEO = "single_video"
    MULTI_PAGE_VIDEO = "multi_page_video"
    COLLECTION = "collection"
    UNKNOWN = "unknown"


class ParsedBiliUrl(BaseModel):
    original_url: str
    normalized_url: str
    bvid: str | None = None
    page: int | None = None
