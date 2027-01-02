from datetime import datetime
from typing import Self

from pydantic import Field, model_validator

from app.models.enums import (
    DiffSide,
    FindingCategory,
    FindingSeverity,
    FindingStatus,
    ReviewStatus,
)
from app.schemas.base import RequestModel, ResponseModel


class ReviewCreate(RequestModel):
    reviewer: str = Field(min_length=1, max_length=100, examples=["alice"])
    summary: str | None = Field(default=None, max_length=20000)


class ReviewUpdate(RequestModel):
    summary: str | None = Field(default=None, max_length=20000)
    status: ReviewStatus | None = None


class CommentCreate(RequestModel):
    body: str = Field(min_length=1, max_length=20000)
    author: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
        description="Defaults to the reviewer of the review session.",
    )
    file_path: str | None = Field(
        default=None,
        min_length=1,
        max_length=1024,
        description="Omit together with `line` for a general (non-inline) comment.",
    )
    line: int | None = Field(default=None, gt=0)
    side: DiffSide = Field(
        default=DiffSide.RIGHT,
        description="RIGHT targets the new version of the file, LEFT the old one.",
    )

    @model_validator(mode="after")
    def require_file_path_and_line_together(self) -> Self:
        if (self.file_path is None) != (self.line is None):
            raise ValueError("file_path and line must be provided together")
        return self


class CommentRead(ResponseModel):
    id: int
    review_session_id: int
    author: str
    body: str
    file_path: str | None
    line: int | None
    side: DiffSide
    published_at: datetime | None
    created_at: datetime
    updated_at: datetime


class FindingCreate(RequestModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=20000)
    category: FindingCategory
    severity: FindingSeverity
    file_path: str | None = Field(default=None, min_length=1, max_length=1024)
    line_start: int | None = Field(default=None, gt=0)
    line_end: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def validate_location(self) -> Self:
        if self.line_start is not None and self.file_path is None:
            raise ValueError("line_start requires file_path")
        if self.line_end is not None:
            if self.line_start is None:
                raise ValueError("line_end requires line_start")
            if self.line_end < self.line_start:
                raise ValueError("line_end must not be before line_start")
        return self


class FindingUpdate(RequestModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=20000)
    category: FindingCategory | None = None
    severity: FindingSeverity | None = None
    status: FindingStatus | None = None


class FindingRead(ResponseModel):
    id: int
    review_session_id: int
    pull_request_id: int
    pull_request_number: int
    repository_full_name: str
    title: str
    description: str | None
    category: FindingCategory
    severity: FindingSeverity
    status: FindingStatus
    file_path: str | None
    line_start: int | None
    line_end: int | None
    resolved_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ReviewRead(ResponseModel):
    id: int
    pull_request_id: int
    pull_request_number: int
    pull_request_title: str
    repository_full_name: str
    reviewer: str
    summary: str | None
    status: ReviewStatus
    head_sha: str
    github_review_id: int | None
    github_review_url: str | None
    published_at: datetime | None
    completed_at: datetime | None
    finding_count: int
    open_finding_count: int
    comment_count: int
    created_at: datetime
    updated_at: datetime


class ReviewDetail(ReviewRead):
    comments: list[CommentRead]
    findings: list[FindingRead]


class PublishResult(ResponseModel):
    review: ReviewRead
    published_comments: int
