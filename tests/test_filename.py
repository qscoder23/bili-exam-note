from app.obsidian.filename import safe_filename, video_note_filename


class TestSafeFilename:
    def test_removes_illegal_chars(self):
        result = safe_filename("test:file?name")
        assert ":" not in result
        assert "?" not in result

    def test_replaces_consecutive_spaces(self):
        result = safe_filename("hello   world")
        assert "  " not in result
        assert result == "hello world"

    def test_truncates_long_names(self):
        long_name = "a" * 100
        result = safe_filename(long_name, max_len=80)
        assert len(result) <= 80

    def test_preserves_chinese_characters(self):
        result = safe_filename("计算机组成原理")
        assert "计算机组成原理" in result

    def test_strips_trailing_spaces_and_dots(self):
        result = safe_filename("hello . ")
        assert not result.endswith(" ")
        assert not result.endswith(".")

    def test_empty_name_returns_untitled(self):
        result = safe_filename("")
        assert result == "untitled"


class TestVideoNoteFilename:
    def test_basic_filename(self):
        result = video_note_filename(order=1, title="计算机的发展")
        assert result.startswith("01")
        assert "计算机的发展" in result
        assert result.endswith(".md")

    def test_filename_without_extension(self):
        result = video_note_filename(order=2, title="你好，计算机", extension="")
        assert not result.endswith(".md")
        assert "02" in result

    def test_cleans_title(self):
        result = video_note_filename(order=1, title="test:file?name")
        assert ":" not in result
        assert "?" not in result
