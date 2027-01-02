from datetime import datetime

from pydantic import Field

from app.schemas.base import RequestModel, ResponseModel

FULL_NAME_PATTERN = r"^[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?/[A-Za-z0-9._-]+$"


class RepositoryCreate(RequestModel):
    full_name: str = Field(
        pattern=FULL_NAME_PATTERN,
        max_length=140,
        description="GitHub repository in `owner/name` form.",
        examples=["octocat/Hello-World"],
    )
    installation_id: int | None = Field(
        default=None,
        gt=0,
        description="GitHub App installation that grants access to the repository.",
    )
    github_repo_id: int | None = Field(default=None, gt=0)
    default_branch: str = Field(default="main", min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    is_private: bool = False


class RepositoryUpdate(RequestModel):
    installation_id: int | None = Field(default=None, gt=0)
    default_branch: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    is_active: bool | None = None


class RepositoryRead(ResponseModel):
    id: int
    github_repo_id: int | None
    installation_id: int | None
    name: str
    full_name: str
    html_url: str
    description: str | None
    default_branch: str
    is_private: bool
    is_active: bool
    last_synced_at: datetime | None
    created_at: datetime
    updated_at: datetime
