from typing import Any

from app.core.errors import AppError
from app.github.schemas import (
    GitHubFile,
    GitHubPullRequest,
    GitHubRepository,
    GitHubReview,
    GitHubReviewComment,
)

SAMPLE_PATCH = (
    "@@ -1,3 +1,4 @@\n"
    " import os\n"
    "-CACHE = {}\n"
    "+CACHE: dict[str, str] = {}\n"
    "+LIMIT = 100\n"
    " \n"
    "\\ No newline at end of file"
)


def github_pull_request_payload(number: int = 7, **overrides: Any) -> dict[str, Any]:
    """A pull request as the GitHub REST API and webhooks describe it."""
    payload: dict[str, Any] = {
        "id": 1000 + number,
        "number": number,
        "title": f"Pull request {number}",
        "body": "Details",
        "state": "open",
        "draft": False,
        "user": {"login": "octocat"},
        "html_url": f"https://github.com/acme/widgets/pull/{number}",
        "head": {"ref": "feature", "sha": "b" * 40},
        "base": {"ref": "main"},
        "created_at": "2026-12-01T10:00:00Z",
        "updated_at": "2026-12-02T10:00:00Z",
        "merged_at": None,
        "closed_at": None,
    }
    return payload | overrides


class FakeGitHubClient:
    """In-memory stand-in for GitHubClient; records write calls."""

    def __init__(self) -> None:
        self.app_configured = False
        self.installation_id: int | None = None
        self.repository = GitHubRepository(
            id=555,
            name="widgets",
            full_name="acme/widgets",
            html_url="https://github.com/acme/widgets",
            description="Widget factory",
            default_branch="trunk",
            private=True,
        )
        self.pull_requests = [
            GitHubPullRequest.from_api(github_pull_request_payload(7)),
            GitHubPullRequest.from_api(
                github_pull_request_payload(
                    6, state="closed", merged_at="2026-12-03T10:00:00Z"
                )
            ),
        ]
        self.files = [
            GitHubFile(
                filename="src/cache.py",
                status="modified",
                additions=2,
                deletions=1,
                changes=3,
                patch=SAMPLE_PATCH,
            ),
            GitHubFile(filename="logo.png", status="added"),
        ]
        self.error: AppError | None = None
        self.created_reviews: list[dict[str, Any]] = []

    def _check(self) -> None:
        if self.error is not None:
            raise self.error

    def get_repository(
        self, full_name: str, installation_id: int | None = None
    ) -> GitHubRepository:
        self._check()
        return self.repository

    def get_repository_installation_id(self, full_name: str) -> int | None:
        self._check()
        return self.installation_id

    def list_pull_requests(
        self, full_name: str, installation_id: int | None = None, **kwargs: Any
    ) -> list[GitHubPullRequest]:
        self._check()
        return self.pull_requests

    def get_pull_request(
        self, full_name: str, number: int, installation_id: int | None = None
    ) -> GitHubPullRequest:
        self._check()
        return GitHubPullRequest.from_api(
            github_pull_request_payload(
                number, title="Refreshed", additions=10, deletions=4, changed_files=2
            )
        )

    def list_pull_request_files(
        self, full_name: str, number: int, installation_id: int | None = None
    ) -> list[GitHubFile]:
        self._check()
        return self.files

    def create_review(
        self,
        full_name: str,
        number: int,
        installation_id: int | None = None,
        *,
        commit_id: str,
        body: str,
        comments: list[GitHubReviewComment],
    ) -> GitHubReview:
        self._check()
        self.created_reviews.append(
            {
                "full_name": full_name,
                "number": number,
                "installation_id": installation_id,
                "commit_id": commit_id,
                "body": body,
                "comments": [comment.model_dump() for comment in comments],
            }
        )
        return GitHubReview(
            id=9001, html_url=f"https://github.com/{full_name}/pull/{number}#review"
        )
