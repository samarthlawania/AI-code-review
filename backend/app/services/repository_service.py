from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.models import Repository
from app.schemas.repository import RepositoryCreate, RepositoryUpdate

_NON_NULLABLE_FIELDS = {"default_branch", "is_active"}


def get_repository(db: Session, repository_id: int) -> Repository:
    repository = db.get(Repository, repository_id)
    if repository is None:
        raise NotFoundError(f"Repository {repository_id} was not found.")
    return repository


def get_repository_by_full_name(db: Session, full_name: str) -> Repository | None:
    return db.scalar(
        select(Repository).where(func.lower(Repository.full_name) == full_name.lower())
    )


def list_repositories(
    db: Session,
    *,
    is_active: bool | None = None,
    search: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Repository]:
    query = select(Repository).order_by(Repository.full_name)
    if is_active is not None:
        query = query.where(Repository.is_active == is_active)
    if search:
        query = query.where(Repository.full_name.icontains(search, autoescape=True))
    return list(db.scalars(query.limit(limit).offset(offset)))


def create_repository(db: Session, data: RepositoryCreate) -> Repository:
    if get_repository_by_full_name(db, data.full_name) is not None:
        raise ConflictError(f"Repository '{data.full_name}' is already connected.")
    repository = Repository(
        **data.model_dump(),
        name=data.full_name.split("/", 1)[1],
        html_url=f"https://github.com/{data.full_name}",
    )
    db.add(repository)
    _commit(db, "Repository conflicts with an already connected repository.")
    return repository


def update_repository(
    db: Session, repository_id: int, data: RepositoryUpdate
) -> Repository:
    repository = get_repository(db, repository_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        if value is None and field in _NON_NULLABLE_FIELDS:
            continue
        setattr(repository, field, value)
    _commit(db, "Repository update conflicts with another repository.")
    db.refresh(repository)
    return repository


def delete_repository(db: Session, repository_id: int) -> None:
    db.delete(get_repository(db, repository_id))
    db.commit()


def _commit(db: Session, conflict_message: str) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(conflict_message) from exc
