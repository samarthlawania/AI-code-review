from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.api.deps import DbSession, Limit, Offset
from app.models import Repository
from app.schemas.common import error_responses
from app.schemas.repository import RepositoryCreate, RepositoryRead, RepositoryUpdate
from app.services import repository_service

router = APIRouter(prefix="/repositories", tags=["repositories"])


@router.post(
    "",
    response_model=RepositoryRead,
    status_code=status.HTTP_201_CREATED,
    summary="Connect a GitHub repository",
    responses=error_responses(409, 422),
)
def create_repository(data: RepositoryCreate, db: DbSession) -> Repository:
    return repository_service.create_repository(db, data)


@router.get("", response_model=list[RepositoryRead], summary="List connected repositories")
def list_repositories(
    db: DbSession,
    is_active: Annotated[bool | None, Query()] = None,
    search: Annotated[
        str | None, Query(max_length=140, description="Match part of `full_name`.")
    ] = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> list[Repository]:
    return repository_service.list_repositories(
        db, is_active=is_active, search=search, limit=limit, offset=offset
    )


@router.get(
    "/{repository_id}",
    response_model=RepositoryRead,
    summary="Get a repository",
    responses=error_responses(404),
)
def get_repository(repository_id: int, db: DbSession) -> Repository:
    return repository_service.get_repository(db, repository_id)


@router.patch(
    "/{repository_id}",
    response_model=RepositoryRead,
    summary="Update repository settings",
    responses=error_responses(404, 409, 422),
)
def update_repository(
    repository_id: int, data: RepositoryUpdate, db: DbSession
) -> Repository:
    return repository_service.update_repository(db, repository_id, data)


@router.delete(
    "/{repository_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Disconnect a repository and delete its review data",
    responses=error_responses(404),
)
def delete_repository(repository_id: int, db: DbSession) -> Response:
    repository_service.delete_repository(db, repository_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
