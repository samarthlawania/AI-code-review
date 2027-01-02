"""Thin, typed client for the GitHub REST API endpoints the platform needs.

Only metadata and diffs are read from GitHub; repository code is never
checked out or executed.
"""

from functools import lru_cache
from typing import Any

import httpx

from app.core.config import settings
from app.core.errors import GitHubError, GitHubNotConfiguredError
from app.github.auth import GitHubAppAuth
from app.github.schemas import (
    GitHubFile,
    GitHubPullRequest,
    GitHubRepository,
    GitHubReview,
    GitHubReviewComment,
)

_PER_PAGE = 100
_MAX_FILE_PAGES = 30  # GitHub returns at most 3000 files per pull request.


class GitHubClient:
    def __init__(
        self,
        *,
        http_client: httpx.Client,
        auth: GitHubAppAuth,
        fallback_token: str | None = None,
    ) -> None:
        self._http = http_client
        self._auth = auth
        self._fallback_token = fallback_token

    @property
    def app_configured(self) -> bool:
        return self._auth.is_configured

    def get_repository(
        self, full_name: str, installation_id: int | None = None
    ) -> GitHubRepository:
        data = self._request("GET", f"/repos/{full_name}", installation_id)
        return GitHubRepository.model_validate(data)

    def get_repository_installation_id(self, full_name: str) -> int | None:
        """Find the app installation covering a repository, if there is one."""
        response = self._send(
            "GET", f"/repos/{full_name}/installation", headers=self._auth.app_headers()
        )
        if response.status_code == httpx.codes.NOT_FOUND:
            return None
        self._raise_for_status(response)
        return int(response.json()["id"])

    def list_pull_requests(
        self,
        full_name: str,
        installation_id: int | None = None,
        *,
        state: str = "all",
        max_pages: int = 3,
    ) -> list[GitHubPullRequest]:
        items = self._paginate(
            f"/repos/{full_name}/pulls",
            installation_id,
            params={"state": state, "sort": "updated", "direction": "desc"},
            max_pages=max_pages,
        )
        return [GitHubPullRequest.from_api(item) for item in items]

    def get_pull_request(
        self, full_name: str, number: int, installation_id: int | None = None
    ) -> GitHubPullRequest:
        data = self._request("GET", f"/repos/{full_name}/pulls/{number}", installation_id)
        return GitHubPullRequest.from_api(data)

    def list_pull_request_files(
        self, full_name: str, number: int, installation_id: int | None = None
    ) -> list[GitHubFile]:
        items = self._paginate(
            f"/repos/{full_name}/pulls/{number}/files",
            installation_id,
            max_pages=_MAX_FILE_PAGES,
        )
        return [GitHubFile.model_validate(item) for item in items]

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
        payload: dict[str, Any] = {
            "commit_id": commit_id,
            "event": "COMMENT",
            "comments": [comment.model_dump() for comment in comments],
        }
        if body:
            payload["body"] = body
        data = self._request(
            "POST",
            f"/repos/{full_name}/pulls/{number}/reviews",
            installation_id,
            json=payload,
            require_auth=True,
        )
        return GitHubReview.model_validate(data)

    def _auth_headers(
        self, installation_id: int | None, *, require_auth: bool
    ) -> dict[str, str]:
        if installation_id is not None and self._auth.is_configured:
            token = self._auth.get_installation_token(installation_id)
            return {"Authorization": f"Bearer {token}"}
        if self._fallback_token:
            return {"Authorization": f"Bearer {self._fallback_token}"}
        if require_auth:
            raise GitHubNotConfiguredError(
                "Writing to GitHub requires GitHub App credentials and an "
                "installation for this repository (or GITHUB_TOKEN)."
            )
        return {}

    def _paginate(
        self,
        path: str,
        installation_id: int | None,
        *,
        params: dict[str, Any] | None = None,
        max_pages: int,
    ) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        for page in range(1, max_pages + 1):
            batch = self._request(
                "GET",
                path,
                installation_id,
                params={**(params or {}), "per_page": _PER_PAGE, "page": page},
            )
            items.extend(batch)
            if len(batch) < _PER_PAGE:
                break
        return items

    def _request(
        self,
        method: str,
        path: str,
        installation_id: int | None,
        *,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
        require_auth: bool = False,
    ) -> Any:
        headers = self._auth_headers(installation_id, require_auth=require_auth)
        response = self._send(method, path, headers=headers, params=params, json=json)
        self._raise_for_status(response)
        return response.json()

    def _send(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        try:
            return self._http.request(method, path, **kwargs)
        except httpx.HTTPError as exc:
            raise GitHubError("Could not reach the GitHub API.") from exc

    @staticmethod
    def _raise_for_status(response: httpx.Response) -> None:
        if response.is_success:
            return
        try:
            body = response.json()
        except ValueError:
            body = {}
        message = body.get("message") if isinstance(body, dict) else None
        raise GitHubError(
            f"GitHub API request failed (HTTP {response.status_code})"
            + (f": {message}" if message else "."),
            details={
                "status_code": response.status_code,
                "errors": body.get("errors") if isinstance(body, dict) else None,
            },
        )


def build_http_client(
    transport: httpx.BaseTransport | None = None,
) -> httpx.Client:
    return httpx.Client(
        base_url=settings.github_api_url,
        timeout=settings.github_timeout_seconds,
        headers={
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "code-review-platform",
        },
        transport=transport,
    )


@lru_cache
def get_github_client() -> GitHubClient:
    http_client = build_http_client()
    auth = GitHubAppAuth(
        app_id=settings.github_app_id,
        private_key=settings.github_app_private_key,
        http_client=http_client,
    )
    token = settings.github_token.get_secret_value() if settings.github_token else None
    return GitHubClient(http_client=http_client, auth=auth, fallback_token=token)
