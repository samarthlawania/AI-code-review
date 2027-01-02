"""Typed views over the parts of GitHub REST payloads the platform uses."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.models.enums import PullRequestState


class GitHubRepository(BaseModel):
    id: int
    name: str
    full_name: str
    html_url: str
    description: str | None = None
    default_branch: str = "main"
    private: bool = False


class GitHubPullRequest(BaseModel):
    id: int
    number: int
    title: str
    body: str | None = None
    state: PullRequestState
    draft: bool = False
    author_login: str | None = None
    html_url: str
    head_ref: str
    head_sha: str
    base_ref: str
    additions: int | None = None
    deletions: int | None = None
    changed_files: int | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    merged_at: datetime | None = None
    closed_at: datetime | None = None

    @classmethod
    def from_api(cls, data: dict[str, Any]) -> "GitHubPullRequest":
        merged = bool(data.get("merged_at"))
        return cls(
            id=data["id"],
            number=data["number"],
            title=data["title"],
            body=data.get("body"),
            state=PullRequestState.MERGED if merged else data["state"],
            draft=bool(data.get("draft", False)),
            author_login=(data.get("user") or {}).get("login"),
            html_url=data["html_url"],
            head_ref=data["head"]["ref"],
            head_sha=data["head"]["sha"],
            base_ref=data["base"]["ref"],
            additions=data.get("additions"),
            deletions=data.get("deletions"),
            changed_files=data.get("changed_files"),
            created_at=data.get("created_at"),
            updated_at=data.get("updated_at"),
            merged_at=data.get("merged_at"),
            closed_at=data.get("closed_at"),
        )


class GitHubFile(BaseModel):
    model_config = ConfigDict(extra="ignore")

    filename: str
    status: str
    additions: int = 0
    deletions: int = 0
    changes: int = 0
    previous_filename: str | None = None
    patch: str | None = None


class GitHubReviewComment(BaseModel):
    path: str
    line: int
    side: str
    body: str


class GitHubReview(BaseModel):
    id: int
    html_url: str | None = None
