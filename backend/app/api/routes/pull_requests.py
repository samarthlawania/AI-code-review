from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import DbSession, GitHub, Limit, Offset
from app.models import PullRequest
from app.models.enums import PullRequestState
from app.schemas.common import error_responses
from app.schemas.pull_request import (
    PullRequestFileRead,
    PullRequestRead,
    RepositorySyncResult,
)
from app.services import pull_request_service

router = APIRouter(tags=["pull requests"])


@router.post(
    "/repositories/{repository_id}/sync",
    response_model=RepositorySyncResult,
    summary="Synchronize repository metadata and pull requests from GitHub",
    responses=error_responses(404, 502, 503),
)
def sync_repository(
    repository_id: int, db: DbSession, github: GitHub
) -> RepositorySyncResult:
    return pull_request_service.sync_repository(db, repository_id, github)


@router.get(
    "/repositories/{repository_id}/pull-requests",
    response_model=list[PullRequestRead],
    summary="List synchronized pull requests of a repository",
    responses=error_responses(404),
)
def list_pull_requests(
    repository_id: int,
    db: DbSession,
    state: Annotated[PullRequestState | None, Query()] = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> list[PullRequest]:
    return pull_request_service.list_pull_requests(
        db, repository_id, state=state, limit=limit, offset=offset
    )


@router.get(
    "/pull-requests/{pull_request_id}",
    response_model=PullRequestRead,
    summary="Get pull request metadata",
    responses=error_responses(404, 502, 503),
)
def get_pull_request(
    pull_request_id: int,
    db: DbSession,
    github: GitHub,
    refresh: Annotated[
        bool, Query(description="Fetch the latest metadata from GitHub first.")
    ] = False,
) -> PullRequest:
    if refresh:
        return pull_request_service.refresh_pull_request(db, pull_request_id, github)
    return pull_request_service.get_pull_request(db, pull_request_id)


@router.get(
    "/pull-requests/{pull_request_id}/files",
    response_model=list[PullRequestFileRead],
    summary="List changed files with parsed diffs (fetched live from GitHub)",
    responses=error_responses(404, 502, 503),
)
def list_pull_request_files(
    pull_request_id: int, db: DbSession, github: GitHub
) -> list[PullRequestFileRead]:
    return pull_request_service.list_pull_request_files(db, pull_request_id, github)
