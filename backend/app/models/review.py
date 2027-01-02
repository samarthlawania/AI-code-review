from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import (
    DiffSide,
    FindingCategory,
    FindingSeverity,
    FindingStatus,
    ReviewStatus,
    sql_in,
)
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.pull_request import PullRequest


class ReviewSession(TimestampMixin, Base):
    __tablename__ = "review_sessions"
    __table_args__ = (
        CheckConstraint(sql_in("status", ReviewStatus), name="ck_review_sessions_status"),
        Index("ix_review_sessions_pull_request_id", "pull_request_id"),
        Index("ix_review_sessions_status", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    pull_request_id: Mapped[int] = mapped_column(
        ForeignKey("pull_requests.id", ondelete="CASCADE"), nullable=False
    )
    reviewer: Mapped[str] = mapped_column(String(100), nullable=False)
    summary: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=ReviewStatus.IN_PROGRESS.value,
        server_default=ReviewStatus.IN_PROGRESS.value,
    )
    head_sha: Mapped[str] = mapped_column(String(64), nullable=False)
    github_review_id: Mapped[int | None] = mapped_column(BigInteger)
    github_review_url: Mapped[str | None] = mapped_column(String)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    pull_request: Mapped[PullRequest] = relationship(back_populates="review_sessions")
    findings: Mapped[list[ReviewFinding]] = relationship(
        back_populates="review_session",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ReviewFinding.id",
    )
    comments: Mapped[list[ReviewComment]] = relationship(
        back_populates="review_session",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ReviewComment.id",
    )

    @property
    def pull_request_number(self) -> int:
        return self.pull_request.number

    @property
    def pull_request_title(self) -> str:
        return self.pull_request.title

    @property
    def repository_full_name(self) -> str:
        return self.pull_request.repository.full_name

    @property
    def finding_count(self) -> int:
        return len(self.findings)

    @property
    def open_finding_count(self) -> int:
        return sum(1 for f in self.findings if f.status == FindingStatus.OPEN.value)

    @property
    def comment_count(self) -> int:
        return len(self.comments)


class ReviewFinding(TimestampMixin, Base):
    __tablename__ = "review_findings"
    __table_args__ = (
        CheckConstraint(
            sql_in("category", FindingCategory), name="ck_review_findings_category"
        ),
        CheckConstraint(
            sql_in("severity", FindingSeverity), name="ck_review_findings_severity"
        ),
        CheckConstraint(sql_in("status", FindingStatus), name="ck_review_findings_status"),
        CheckConstraint(
            "line_end IS NULL OR (line_start IS NOT NULL AND line_end >= line_start)",
            name="ck_review_findings_line_range",
        ),
        Index("ix_review_findings_review_session_id", "review_session_id"),
        Index("ix_review_findings_status", "status"),
        Index("ix_review_findings_severity", "severity"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    review_session_id: Mapped[int] = mapped_column(
        ForeignKey("review_sessions.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(20), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=FindingStatus.OPEN.value,
        server_default=FindingStatus.OPEN.value,
    )
    file_path: Mapped[str | None] = mapped_column(String)
    line_start: Mapped[int | None] = mapped_column(Integer)
    line_end: Mapped[int | None] = mapped_column(Integer)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    review_session: Mapped[ReviewSession] = relationship(back_populates="findings")

    @property
    def pull_request_id(self) -> int:
        return self.review_session.pull_request_id

    @property
    def pull_request_number(self) -> int:
        return self.review_session.pull_request_number

    @property
    def repository_full_name(self) -> str:
        return self.review_session.repository_full_name


class ReviewComment(TimestampMixin, Base):
    __tablename__ = "review_comments"
    __table_args__ = (
        CheckConstraint(sql_in("side", DiffSide), name="ck_review_comments_side"),
        CheckConstraint(
            "(file_path IS NULL) = (line IS NULL)",
            name="ck_review_comments_file_path_line",
        ),
        Index("ix_review_comments_review_session_id", "review_session_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    review_session_id: Mapped[int] = mapped_column(
        ForeignKey("review_sessions.id", ondelete="CASCADE"), nullable=False
    )
    author: Mapped[str] = mapped_column(String(100), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    file_path: Mapped[str | None] = mapped_column(String)
    line: Mapped[int | None] = mapped_column(Integer)
    side: Mapped[str] = mapped_column(
        String(5),
        nullable=False,
        default=DiffSide.RIGHT.value,
        server_default=DiffSide.RIGHT.value,
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    review_session: Mapped[ReviewSession] = relationship(back_populates="comments")
