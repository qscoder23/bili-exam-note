from pydantic import BaseModel, Field


class TranscriptSegment(BaseModel):
    start: float = Field(..., description="开始时间，单位秒")
    end: float = Field(..., description="结束时间，单位秒")
    text: str = Field(..., description="字幕文本")


class TranscriptChunk(BaseModel):
    index: int
    start: float
    end: float
    text: str
