from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.errors import NotFoundError
from app.github.client import GitHubClient
from app.github.diff import parse_patch
from app.github.schemas import GitHubPullRequest
from app.models import PullRequest, Repository
from app.models.enums import PullRequestState
from app.schemas.pull_request import PullRequestFileRead, RepositorySyncResult
from app.schemas.repository import RepositoryRead
from app.services import repository_service


def get_pull_request(db: Session, pull_request_id: int) -> PullRequest:
    pull_request = db.get(
        PullRequest, pull_request_id, options=[joinedload(PullRequest.repository)]
    )
    if pull_request is None:
        raise NotFoundError(f"Pull request {pull_request_id} was not found.")
    return pull_request


def list_pull_requests(
    db: Session,
    repository_id: int,
    *,
    state: PullRequestState | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[PullRequest]:
    repository_service.get_repository(db, repository_id)
    query = (
        select(PullRequest)
        .options(joinedload(PullRequest.repository))
        .where(PullRequest.repository_id == repository_id)
        .order_by(PullRequest.number.desc())
    )
    if state is not None:
        query = query.where(PullRequest.state == state.value)
    return list(db.scalars(query.limit(limit).offset(offset)))


def upsert_pull_request(
    db: Session, repository: Repository, data: GitHubPullRequest
) -> PullRequest:
    """Insert or update the local copy of a GitHub pull request (no commit)."""
    pull_request = db.scalar(
        select(PullRequest).where(
            PullRequest.repository_id == repository.id,
            PullRequest.number == data.number,
        )
    )
    if pull_request is None:
        pull_request = PullRequest(repository=repository, number=data.number)
        db.add(pull_request)
    pull_request.github_pr_id = data.id
    pull_request.title = data.title
    pull_request.body = data.body
    pull_request.state = data.state.value
    pull_request.is_draft = data.draft
    pull_request.author_login = data.author_login
    pull_request.html_url = data.html_url
    pull_request.head_ref = data.head_ref
    pull_request.head_sha = data.head_sha
    pull_request.base_ref = data.base_ref
    pull_request.github_created_at = data.created_at
    pull_request.github_updated_at = data.updated_at
    pull_request.merged_at = data.merged_at
    pull_request.closed_at = data.closed_at
    # The list endpoint omits size statistics; keep what a detail fetch stored.
    for field in ("additions", "deletions", "changed_files"):
        value = getattr(data, field)
        if value is not None:
            setattr(pull_request, field, value)
    return pull_request


def refresh_pull_request(
    db: Session, pull_request_id: int, github: GitHubClient
) -> PullRequest:
    pull_request = get_pull_request(db, pull_request_id)
    repository = pull_request.repository
    data = github.get_pull_request(
        repository.full_name, pull_request.number, repository.installation_id
    )
    upsert_pull_request(db, repository, data)
    db.commit()
    db.refresh(pull_request)
    return pull_request


def sync_repository(
    db: Session, repository_id: int, github: GitHubClient
) -> RepositorySyncResult:
    """Refresh repository metadata and pull requests from GitHub."""
    repository = repository_service.get_repository(db, repository_id)
    if repository.installation_id is None and github.app_configured:
        repository.installation_id = github.get_repository_installation_id(
            repository.full_name
        )

    metadata = github.get_repository(repository.full_name, repository.installation_id)
    repository.github_repo_id = metadata.id
    repository.name = metadata.name
    repository.full_name = metadata.full_name
    repository.html_url = metadata.html_url
    repository.description = metadata.description
    repository.default_branch = metadata.default_branch
    repository.is_private = metadata.private

    pull_requests = github.list_pull_requests(
        repository.full_name, repository.installation_id
    )
    for data in pull_requests:
        upsert_pull_request(db, repository, data)
    repository.last_synced_at = datetime.now(UTC)
    db.commit()
    db.refresh(repository)
    return RepositorySyncResult(
        repository=RepositoryRead.model_validate(repository),
        pull_requests_synced=len(pull_requests),
    )


def list_pull_request_files(
    db: Session, pull_request_id: int, github: GitHubClient
) -> list[PullRequestFileRead]:
    pull_request = get_pull_request(db, pull_request_id)
    repository = pull_request.repository
    files = github.list_pull_request_files(
        repository.full_name, pull_request.number, repository.installation_id
    )
    return [
        PullRequestFileRead(
            filename=file.filename,
            previous_filename=file.previous_filename,
            status=file.status,
            additions=file.additions,
            deletions=file.deletions,
            changes=file.changes,
            patch=file.patch,
            hunks=parse_patch(file.patch),  # type: ignore[arg-type]
        )
        for file in files
    ]
