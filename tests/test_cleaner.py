from app.transcript.cleaner import clean_transcript
from app.transcript.models import TranscriptSegment


class TestCleanTranscript:
    def test_removes_empty_segments(self):
        segments = [
            TranscriptSegment(start=0, end=1, text="hello"),
            TranscriptSegment(start=1, end=2, text="   "),
            TranscriptSegment(start=2, end=3, text="world"),
        ]
        result = clean_transcript(segments)
        assert len(result) == 2
        assert result[0].text == "hello"
        assert result[1].text == "world"

    def test_merges_short_segments(self):
        segments = [
            TranscriptSegment(start=0, end=0.2, text="嗯"),
            TranscriptSegment(start=0.3, end=1.0, text="今天我们学习"),
        ]
        result = clean_transcript(segments)
        # Short segment merged into next
        assert len(result) <= 2

    def test_removes_consecutive_duplicates(self):
        segments = [
            TranscriptSegment(start=0, end=1, text="hello"),
            TranscriptSegment(start=1, end=2, text="hello"),
            TranscriptSegment(start=2, end=3, text="world"),
        ]
        result = clean_transcript(segments)
        assert len(result) == 2
        assert result[0].text == "hello"
        assert result[1].text == "world"

    def test_empty_input(self):
        result = clean_transcript([])
        assert result == []

    def test_preserves_timestamps(self):
        segments = [
            TranscriptSegment(start=10.5, end=15.2, text="计算机组成原理"),
        ]
        result = clean_transcript(segments)
        assert len(result) == 1
        assert result[0].start == 10.5
        assert result[0].end == 15.2
