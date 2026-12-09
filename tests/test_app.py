import pytest
from fastapi.testclient import TestClient

from app import create_app
from store import MemoryStore


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(MemoryStore()), base_url="http://snip.test", follow_redirects=False)


def test_create_and_follow_link(client: TestClient) -> None:
    res = client.post("/api/links", json={"url": "https://example.com/page"})
    assert res.status_code == 201
    body = res.json()
    assert len(body["code"]) == 6
    assert body["short_url"].endswith("/" + body["code"])

    redirect = client.get("/" + body["code"])
    assert redirect.status_code == 307
    assert redirect.headers["location"] == "https://example.com/page"


def test_clicks_are_counted(client: TestClient) -> None:
    code = client.post("/api/links", json={"url": "https://example.com"}).json()["code"]
    for _ in range(3):
        client.get("/" + code)
    assert client.get(f"/api/links/{code}").json()["clicks"] == 3


def test_adds_https_when_scheme_missing(client: TestClient) -> None:
    res = client.post("/api/links", json={"url": "github.com/emmy1472"})
    assert res.json()["url"] == "https://github.com/emmy1472"


def test_custom_alias_and_duplicate(client: TestClient) -> None:
    first = client.post("/api/links", json={"url": "https://example.com", "alias": "my-link"})
    assert first.status_code == 201
    assert first.json()["code"] == "my-link"
    dup = client.post("/api/links", json={"url": "https://other.com", "alias": "my-link"})
    assert dup.status_code == 409


@pytest.mark.parametrize("alias", ["ab", "has space", "docs", "api", "x" * 33])
def test_rejects_bad_aliases(client: TestClient, alias: str) -> None:
    res = client.post("/api/links", json={"url": "https://example.com", "alias": alias})
    assert res.status_code == 422


@pytest.mark.parametrize("url", ["javascript:alert(1)", "ftp://files.com", "notaurl", "https://"])
def test_rejects_bad_urls(client: TestClient, url: str) -> None:
    assert client.post("/api/links", json={"url": url}).status_code == 422


def test_rejects_shortening_own_links(client: TestClient) -> None:
    res = client.post("/api/links", json={"url": "http://snip.test/abc123"})
    assert res.status_code == 400


def test_unknown_code_returns_404(client: TestClient) -> None:
    assert client.get("/nope123").status_code == 404
    assert client.get("/api/links/nope123").status_code == 404


def test_home_and_docs_are_served(client: TestClient) -> None:
    assert "Snip" in client.get("/").text
    assert client.get("/docs").status_code == 200
    assert client.get("/health").json()["status"] == "ok"
