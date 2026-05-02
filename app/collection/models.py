from __future__ import annotations

from pydantic import BaseModel, Field


class CourseVideo(BaseModel):
    order: int = Field(..., description="合集中的顺序，从 1 开始")
    chapter: str = Field(default="未分类", description="所属章节")
    section: str | None = Field(default=None, description="小节编号，例如 1.2.1")
    title: str = Field(..., description="视频标题")
    bvid: str | None = None
    aid: int | None = None
    cid: int | None = None
    page: int | None = None
    duration: int | None = None
    url: str
    uploader: str | None = None


class CourseChapter(BaseModel):
    order: int
    name: str
    videos: list[CourseVideo] = Field(default_factory=list)


class CourseManifest(BaseModel):
    course_title: str
    source_url: str
    platform: str = "bilibili"
    subject: str | None = None
    course: str | None = None
    uploader: str | None = None
    videos: list[CourseVideo] = Field(default_factory=list)
    chapters: list[CourseChapter] = Field(default_factory=list)
