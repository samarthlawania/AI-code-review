from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.models.enums import PullRequestState
from app.schemas.base import ResponseModel
from app.schemas.repository import RepositoryRead


class PullRequestRead(ResponseModel):
    id: int
    repository_id: int
    repository_full_name: str
    number: int
    title: str
    body: str | None
    state: PullRequestState
    is_draft: bool
    author_login: str | None
    html_url: str
    head_ref: str
    head_sha: str
    base_ref: str
    additions: int | None
    deletions: int | None
    changed_files: int | None
    github_created_at: datetime | None
    github_updated_at: datetime | None
    merged_at: datetime | None
    closed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class DiffLineRead(ResponseModel):
    type: Literal["context", "addition", "deletion"]
    content: str
    old_line: int | None
    new_line: int | None


class DiffHunkRead(ResponseModel):
    header: str
    old_start: int
    old_lines: int
    new_start: int
    new_lines: int
    lines: list[DiffLineRead]


class PullRequestFileRead(BaseModel):
    filename: str
    previous_filename: str | None
    status: str
    additions: int
    deletions: int
    changes: int
    patch: str | None
    hunks: list[DiffHunkRead]


class RepositorySyncResult(BaseModel):
    repository: RepositoryRead
    pull_requests_synced: int
