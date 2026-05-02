from app.bilibili.subtitle import _select_best_subtitle
from app.errors import SubtitleNotFoundError


class TestSelectBestSubtitle:
    def test_prefers_human_chinese_cc(self):
        subs = [
            {"lan_doc": "中文（AI字幕）", "lan": "zh-CN", "subtitle_url": "https://ai.example.com"},
            {"lan_doc": "中文（人工字幕）", "lan": "zh-CN", "subtitle_url": "https://human.example.com"},
        ]
        result = _select_best_subtitle(subs)
        assert "人工" in str(result["lan_doc"])

    def test_falls_back_to_ai_chinese(self):
        subs = [
            {"lan_doc": "English", "lan": "en", "subtitle_url": "https://en.example.com"},
            {"lan_doc": "中文（AI字幕）", "lan": "zh-CN", "subtitle_url": "https://ai.example.com"},
        ]
        result = _select_best_subtitle(subs)
        assert "中文" in str(result["lan_doc"])

    def test_falls_back_to_zh_language_code(self):
        subs = [
            {"lan_doc": "日本語", "lan": "ja", "subtitle_url": "https://ja.example.com"},
            {"lan_doc": "Chinese", "lan": "zh-CN", "subtitle_url": "https://zh.example.com"},
        ]
        result = _select_best_subtitle(subs)
        assert result["lan"] == "zh-CN"

    def test_falls_back_to_first_available(self):
        subs = [
            {"lan_doc": "日本語", "lan": "ja", "subtitle_url": "https://ja.example.com"},
            {"lan_doc": "English", "lan": "en", "subtitle_url": "https://en.example.com"},
        ]
        result = _select_best_subtitle(subs)
        assert result["lan"] == "ja"

    def test_empty_list_raises(self):
        import pytest
        with pytest.raises(SubtitleNotFoundError):
            _select_best_subtitle([])
