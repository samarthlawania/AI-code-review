import json
from collections.abc import Callable

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from app.core.errors import GitHubError, GitHubNotConfiguredError
from app.github.auth import GitHubAppAuth
from app.github.client import GitHubClient, build_http_client
from app.github.schemas import GitHubReviewComment
from tests.fakes import github_pull_request_payload

Handler = Callable[[httpx.Request], httpx.Response]


@pytest.fixture(scope="module")
def private_key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(scope="module")
def private_key_pem(private_key: rsa.RSAPrivateKey) -> str:
    return private_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()


def make_client(
    handler: Handler,
    *,
    private_key_pem: str | None = None,
    fallback_token: str | None = None,
    clock: Callable[[], float] | None = None,
) -> GitHubClient:
    http_client = build_http_client(httpx.MockTransport(handler))
    auth = GitHubAppAuth(
        app_id=123 if private_key_pem else None,
        private_key=private_key_pem,
        http_client=http_client,
        **({"clock": clock} if clock else {}),
    )
    return GitHubClient(http_client=http_client, auth=auth, fallback_token=fallback_token)


def token_response(token: str = "installation-token") -> httpx.Response:
    return httpx.Response(
        201, json={"token": token, "expires_at": "2099-01-01T00:00:00Z"}
    )


def test_app_jwt_is_signed_with_the_app_key(
    private_key: rsa.RSAPrivateKey, private_key_pem: str
) -> None:
    auth = GitHubAppAuth(
        app_id=123,
        private_key=private_key_pem,
        http_client=httpx.Client(),
        clock=lambda: 1_000_000.0,
    )

    claims = jwt.decode(
        auth.create_app_jwt(),
        private_key.public_key(),
        algorithms=["RS256"],
        options={"verify_exp": False, "verify_iat": False},
    )

    assert claims == {"iss": "123", "iat": 999_940, "exp": 1_000_540}


def test_installation_token_is_requested_once_and_reused(private_key_pem: str) -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path == "/app/installations/42/access_tokens":
            return token_response()
        return httpx.Response(200, json=github_pull_request_payload(7))

    client = make_client(handler, private_key_pem=private_key_pem)
    client.get_pull_request("acme/widgets", 7, 42)
    client.get_pull_request("acme/widgets", 7, 42)

    paths = [request.url.path for request in requests]
    assert paths.count("/app/installations/42/access_tokens") == 1
    assert requests[0].headers["Authorization"].startswith("Bearer ey")
    assert requests[1].headers["Authorization"] == "Bearer installation-token"
    assert requests[1].headers["X-GitHub-Api-Version"] == "2022-11-28"


def test_expired_installation_token_is_renewed(private_key_pem: str) -> None:
    now = [1_000_000.0]
    issued = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal issued
        if request.url.path.endswith("/access_tokens"):
            issued += 1
            return httpx.Response(
                201, json={"token": f"t{issued}", "expires_at": "1970-01-12T14:46:40Z"}
            )  # expires at t=1_003_600... close enough to "one hour later"
        return httpx.Response(200, json=github_pull_request_payload(7))

    client = make_client(handler, private_key_pem=private_key_pem, clock=lambda: now[0])
    client.get_pull_request("acme/widgets", 7, 42)
    now[0] += 3600
    client.get_pull_request("acme/widgets", 7, 42)

    assert issued == 2


def test_unconfigured_app_cannot_sign_tokens() -> None:
    auth = GitHubAppAuth(app_id=None, private_key=None, http_client=httpx.Client())

    assert not auth.is_configured
    with pytest.raises(GitHubNotConfiguredError):
        auth.create_app_jwt()


def test_reads_fall_back_to_token_or_anonymous_access() -> None:
    seen: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers.get("Authorization"))
        return httpx.Response(200, json=github_pull_request_payload(7))

    make_client(handler).get_pull_request("acme/widgets", 7)
    make_client(handler, fallback_token="pat").get_pull_request("acme/widgets", 7, 42)

    assert seen == [None, "Bearer pat"]


def test_list_pull_requests_follows_pagination() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        page = int(request.url.params["page"])
        count = 100 if page == 1 else 2
        start = (page - 1) * 100
        return httpx.Response(
            200,
            json=[github_pull_request_payload(start + i + 1) for i in range(count)],
        )

    pull_requests = make_client(handler).list_pull_requests("acme/widgets")

    assert len(pull_requests) == 102
    assert pull_requests[0].author_login == "octocat"


def test_merged_pull_request_state_is_derived() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=github_pull_request_payload(
                7, state="closed", merged_at="2026-12-03T10:00:00Z"
            ),
        )

    assert make_client(handler).get_pull_request("acme/widgets", 7).state == "merged"


def test_create_review_posts_inline_comments(private_key_pem: str) -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/access_tokens"):
            return token_response()
        captured["path"] = request.url.path
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"id": 77, "html_url": "https://example/review"})

    review = make_client(handler, private_key_pem=private_key_pem).create_review(
        "acme/widgets",
        7,
        42,
        commit_id="abc",
        body="Summary",
        comments=[GitHubReviewComment(path="a.py", line=3, side="RIGHT", body="Hm")],
    )

    assert review.id == 77
    assert captured["path"] == "/repos/acme/widgets/pulls/7/reviews"
    assert captured["body"] == {
        "commit_id": "abc",
        "event": "COMMENT",
        "body": "Summary",
        "comments": [{"path": "a.py", "line": 3, "side": "RIGHT", "body": "Hm"}],
    }


def test_create_review_requires_credentials() -> None:
    client = make_client(lambda request: httpx.Response(500))

    with pytest.raises(GitHubNotConfiguredError):
        client.create_review("acme/widgets", 7, commit_id="abc", body="x", comments=[])


def test_github_failures_become_github_errors() -> None:
    def not_found(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"message": "Not Found"})

    def unreachable(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom")

    with pytest.raises(GitHubError, match="HTTP 404.*Not Found"):
        make_client(not_found).get_repository("acme/missing")
    with pytest.raises(GitHubError, match="Could not reach"):
        make_client(unreachable).get_repository("acme/widgets")


def test_installation_lookup_returns_none_when_app_is_not_installed(
    private_key_pem: str,
) -> None:
    client = make_client(
        lambda request: httpx.Response(404, json={"message": "Not Found"}),
        private_key_pem=private_key_pem,
    )

    assert client.get_repository_installation_id("acme/widgets") is None
