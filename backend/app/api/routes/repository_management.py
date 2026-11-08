from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.repository import Repository

router = APIRouter(
    prefix="/api/v1/repositories",
    tags=["repository_management"],
)


class RepositoryWrite(BaseModel):
    github_repo_id: int | None = None
    name: str
    full_name: str
    html_url: str
    default_branch: str = "main"


class RepositoryResponse(RepositoryWrite):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime


def _commit_repository(db: Session, repository: Repository) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Repository conflicts with an existing repository.",
        ) from exc
    db.refresh(repository)


def _get_repository(db: Session, repository_id: int) -> Repository:
    repository = db.get(Repository, repository_id)
    if repository is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found.",
        )
    return repository


@router.post(
    "",
    response_model=RepositoryResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_repository(
    repository_data: RepositoryWrite,
    db: Session = Depends(get_db),
) -> Repository:
    repository = Repository(**repository_data.model_dump())
    db.add(repository)
    _commit_repository(db, repository)
    return repository


@router.get("", response_model=list[RepositoryResponse])
def list_repositories(db: Session = Depends(get_db)) -> list[Repository]:
    return list(db.scalars(select(Repository).order_by(Repository.id)).all())


@router.get("/{repository_id}", response_model=RepositoryResponse)
def get_repository(
    repository_id: int,
    db: Session = Depends(get_db),
) -> Repository:
    return _get_repository(db, repository_id)


@router.put("/{repository_id}", response_model=RepositoryResponse)
def update_repository(
    repository_id: int,
    repository_data: RepositoryWrite,
    db: Session = Depends(get_db),
) -> Repository:
    repository = _get_repository(db, repository_id)
    for field, value in repository_data.model_dump().items():
        setattr(repository, field, value)
    _commit_repository(db, repository)
    return repository


@router.delete("/{repository_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_repository(
    repository_id: int,
    db: Session = Depends(get_db),
) -> Response:
    repository = _get_repository(db, repository_id)
    db.delete(repository)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
