"""Storage backends for short links.

`SupabaseStore` talks to Postgres through Supabase's REST API (PostgREST).
`MemoryStore` is used for tests and when no database is configured.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Protocol

import httpx


@dataclass
class Link:
    code: str
    url: str
    clicks: int
    created_at: str


class CodeTaken(Exception):
    """Raised when a short code already exists."""


class LinkStore(Protocol):
    async def create(self, code: str, url: str) -> Link: ...
    async def get(self, code: str) -> Link | None: ...
    async def hit(self, code: str) -> None: ...


class MemoryStore:
    def __init__(self) -> None:
        self._links: dict[str, Link] = {}

    async def create(self, code: str, url: str) -> Link:
        if code in self._links:
            raise CodeTaken(code)
        link = Link(code, url, 0, datetime.now(timezone.utc).isoformat())
        self._links[code] = link
        return link

    async def get(self, code: str) -> Link | None:
        return self._links.get(code)

    async def hit(self, code: str) -> None:
        if code in self._links:
            self._links[code].clicks += 1


class SupabaseStore:
    def __init__(self, url: str, service_key: str) -> None:
        self._client = httpx.AsyncClient(
            base_url=url.rstrip("/") + "/rest/v1",
            headers={"apikey": service_key, "Authorization": f"Bearer {service_key}"},
            timeout=10,
        )

    async def create(self, code: str, url: str) -> Link:
        res = await self._client.post(
            "/links",
            json={"code": code, "url": url},
            headers={"Prefer": "return=representation"},
        )
        if res.status_code == 409:
            raise CodeTaken(code)
        res.raise_for_status()
        return Link(**res.json()[0])

    async def get(self, code: str) -> Link | None:
        res = await self._client.get("/links", params={"code": f"eq.{code}", "select": "*"})
        res.raise_for_status()
        rows = res.json()
        return Link(**rows[0]) if rows else None

    async def hit(self, code: str) -> None:
        res = await self._client.post("/rpc/increment_clicks", json={"p_code": code})
        res.raise_for_status()


def store_from_env() -> LinkStore:
    url = os.environ.get("SUPABASE_URL")
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
    if url and key:
        return SupabaseStore(url, key)
    return MemoryStore()
