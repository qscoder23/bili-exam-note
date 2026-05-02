from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class VideoStatus(StrEnum):
    """Processing states for a single video in the batch pipeline.

    Non-terminal states (PENDING through WRITING) mean "needs processing"
    on resume. Terminal states: COMPLETE, FAILED, SKIPPED.
    """
    PENDING = "pending"
    FETCHING_SUBTITLE = "fetching_subtitle"
    TRANSCRIBING = "transcribing"
    CLEANING = "cleaning"
    CHUNKING = "chunking"
    SUMMARIZING = "summarizing"
    GENERATING_NOTE = "generating_note"
    WRITING = "writing"
    COMPLETE = "complete"
    FAILED = "failed"
    SKIPPED = "skipped"


class VideoProgress(BaseModel):
    """Represents a single video's processing state row in collection_videos."""
    id: int | None = Field(default=None, description="DB row ID")
    order_index: int = Field(..., description="Video order in collection")
    title: str = Field(..., description="Video title")
    bvid: str | None = Field(default=None, description="B站 BV ID")
    status: VideoStatus = Field(default=VideoStatus.PENDING)
    error: str | None = Field(default=None, description="Error message if FAILED")
    retry_count: int = Field(default=0, description="Number of retry attempts")
    token_usage: int = Field(default=0, description="Total tokens used")
    processing_time_ms: int | None = Field(default=None)
    started_at: str | None = Field(default=None)
    completed_at: str | None = Field(default=None)


class BatchJobConfig(BaseModel):
    """Configuration for a batch processing run."""
    manifest_path: str = Field(..., description="Path to manifest YAML file")
    resume: bool = Field(default=False, description="Resume from last state")
    limit: int | None = Field(default=None, description="Max videos to process")
    skip_existing: bool = Field(default=False, description="Skip videos with existing output files")
    max_retries: int = Field(default=3, description="Max retries per video before auto-skip")


class BatchReport(BaseModel):
    """Processing report generated at batch completion."""
    total_processed: int = Field(..., description="Total videos attempted")
    succeeded: int = Field(default=0)
    failed: int = Field(default=0)
    skipped: int = Field(default=0)
    total_token_usage: int = Field(default=0, description="Total tokens consumed")
    elapsed_seconds: float = Field(..., description="Wall-clock duration")
    failures: list[dict] = Field(default_factory=list, description="Per-failure details")
