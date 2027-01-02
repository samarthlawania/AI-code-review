"""GitHub App authentication.

The app signs a short-lived JWT with its private key and exchanges it for an
installation access token scoped to the repositories of one installation.
Installation tokens are cached in memory until shortly before they expire.
"""

import threading
import time
from collections.abc import Callable
from datetime import datetime

import httpx
import jwt

from app.core.errors import GitHubError, GitHubNotConfiguredError

_JWT_LIFETIME_SECONDS = 9 * 60
_CLOCK_DRIFT_SECONDS = 60
_TOKEN_EXPIRY_MARGIN_SECONDS = 60


class GitHubAppAuth:
    def __init__(
        self,
        *,
        app_id: int | None,
        private_key: str | None,
        http_client: httpx.Client,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._app_id = app_id
        self._private_key = private_key
        self._http = http_client
        self._clock = clock
        self._tokens: dict[int, tuple[str, float]] = {}
        self._lock = threading.Lock()

    @property
    def is_configured(self) -> bool:
        return self._app_id is not None and bool(self._private_key)

    def create_app_jwt(self) -> str:
        if not self.is_configured:
            raise GitHubNotConfiguredError(
                "GitHub App credentials are not configured. Set GITHUB_APP_ID and "
                "GITHUB_PRIVATE_KEY_PATH (or GITHUB_PRIVATE_KEY)."
            )
        now = int(self._clock())
        payload = {
            "iat": now - _CLOCK_DRIFT_SECONDS,
            "exp": now + _JWT_LIFETIME_SECONDS,
            "iss": str(self._app_id),
        }
        try:
            return jwt.encode(payload, self._private_key or "", algorithm="RS256")
        except (ValueError, TypeError, jwt.PyJWTError) as exc:
            raise GitHubNotConfiguredError(
                "The GitHub App private key could not be used to sign a token."
            ) from exc

    def app_headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.create_app_jwt()}"}

    def get_installation_token(self, installation_id: int) -> str:
        with self._lock:
            cached = self._tokens.get(installation_id)
            if cached and cached[1] - _TOKEN_EXPIRY_MARGIN_SECONDS > self._clock():
                return cached[0]
            token, expires_at = self._request_installation_token(installation_id)
            self._tokens[installation_id] = (token, expires_at)
            return token

    def _request_installation_token(self, installation_id: int) -> tuple[str, float]:
        try:
            response = self._http.post(
                f"/app/installations/{installation_id}/access_tokens",
                headers=self.app_headers(),
            )
        except httpx.HTTPError as exc:
            raise GitHubError("Could not reach GitHub to authenticate.") from exc
        if response.status_code != httpx.codes.CREATED:
            raise GitHubError(
                f"GitHub refused an access token for installation {installation_id} "
                f"(HTTP {response.status_code}).",
            )
        data = response.json()
        expires_at = datetime.fromisoformat(
            data["expires_at"].replace("Z", "+00:00")
        ).timestamp()
        return data["token"], expires_at
