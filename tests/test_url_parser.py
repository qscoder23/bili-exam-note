import pytest
from app.bilibili.url_parser import parse_bili_url, normalize_bv_url
from app.bilibili.models import ParsedBiliUrl
from app.errors import BiliUrlParseError


class TestNormalizeBvUrl:
    def test_normal_bv_url(self):
        url = "https://www.bilibili.com/video/BV1ps4y1d73V"
        result = normalize_bv_url(url)
        assert result == "https://www.bilibili.com/video/BV1ps4y1d73V"

    def test_bv_url_with_query_params(self):
        url = "https://www.bilibili.com/video/BV1ps4y1d73V?p=2&t=30"
        result = normalize_bv_url(url)
        assert result == "https://www.bilibili.com/video/BV1ps4y1d73V"

    def test_bv_url_with_trailing_slash(self):
        url = "https://www.bilibili.com/video/BV1ps4y1d73V/"
        result = normalize_bv_url(url)
        assert result == "https://www.bilibili.com/video/BV1ps4y1d73V"


class TestParseBiliUrl:
    def test_normal_bv_url(self):
        url = "https://www.bilibili.com/video/BV1ps4y1d73V"
        result = parse_bili_url(url)
        assert isinstance(result, ParsedBiliUrl)
        assert result.bvid == "BV1ps4y1d73V"
        assert result.page is None

    def test_bv_url_with_page(self):
        url = "https://www.bilibili.com/video/BV1ps4y1d73V?p=2"
        result = parse_bili_url(url)
        assert result.bvid == "BV1ps4y1d73V"
        assert result.page == 2

    def test_bv_url_with_page_uppercase(self):
        url = "https://www.bilibili.com/video/BV1ps4y1d73V?P=2"
        result = parse_bili_url(url)
        assert result.page == 2

    def test_b23_short_link_returns_none_bvid(self):
        """b23.tv short link: reserved interface, returns ParsedBiliUrl with bvid=None."""
        url = "https://b23.tv/xxxxxx"
        result = parse_bili_url(url)
        assert isinstance(result, ParsedBiliUrl)
        assert result.bvid is None
        assert result.original_url == url

    def test_invalid_url_raises_error(self):
        with pytest.raises(BiliUrlParseError):
            parse_bili_url("https://www.example.com/video/123")

    def test_non_bilibili_url_raises_error(self):
        with pytest.raises(BiliUrlParseError):
            parse_bili_url("not-a-url")

    def test_empty_url_raises_error(self):
        with pytest.raises(BiliUrlParseError):
            parse_bili_url("")

    def test_page_zero_is_treated_as_no_page(self):
        url = "https://www.bilibili.com/video/BV1ps4y1d73V?p=0"
        result = parse_bili_url(url)
        assert result.page is None
