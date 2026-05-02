from app.transcript.chunker import chunk_transcript
from app.transcript.models import TranscriptSegment


class TestChunkTranscript:
    def test_chunks_by_size(self):
        segments = [
            TranscriptSegment(start=0, end=1, text="A" * 800),
            TranscriptSegment(start=1, end=2, text="B" * 800),
            TranscriptSegment(start=2, end=3, text="C" * 800),
        ]
        # 2400 chars total, min 1500, max 3000 — should be 1 chunk
        chunks = chunk_transcript(segments, min_chars=1500, max_chars=3000)
        assert len(chunks) == 1

    def test_splits_when_exceeding_max(self):
        segments = [
            TranscriptSegment(start=0, end=1, text="A" * 1600),
            TranscriptSegment(start=1, end=2, text="B" * 1600),
        ]
        # First chunk hits 1600 (>=1500 min), second chunk starts — 2 chunks
        chunks = chunk_transcript(segments, min_chars=1500, max_chars=3000)
        assert len(chunks) == 2
        assert chunks[0].index == 0
        assert chunks[1].index == 1

    def test_preserves_boundaries(self):
        segments = [
            TranscriptSegment(start=10.0, end=20.0, text="第一部分"),
            TranscriptSegment(start=20.5, end=30.0, text="第二部分"),
        ]
        chunks = chunk_transcript(segments, min_chars=5, max_chars=100)
        assert len(chunks) == 1
        assert chunks[0].start == 10.0
        assert chunks[0].end == 30.0

    def test_empty_input(self):
        chunks = chunk_transcript([])
        assert chunks == []
