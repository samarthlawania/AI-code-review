from typing import Annotated

from fastapi import Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.github.client import GitHubClient, get_github_client

DbSession = Annotated[Session, Depends(get_db)]
GitHub = Annotated[GitHubClient, Depends(get_github_client)]
Limit = Annotated[int, Query(ge=1, le=200, description="Maximum rows to return.")]
Offset = Annotated[int, Query(ge=0, description="Rows to skip.")]
