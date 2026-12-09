"""Snip: a small URL shortener API built with FastAPI."""

from __future__ import annotations

import re
import secrets
import string
from pathlib import Path
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field, field_validator

from store import CodeTaken, Link, LinkStore, store_from_env

ALPHABET = string.ascii_letters + string.digits
CODE_RE = re.compile(r"^[A-Za-z0-9_-]{3,32}$")
RESERVED = {"api", "docs", "redoc", "openapi", "openapi.json", "static", "health", "favicon.ico", "robots.txt", "admin"}
INDEX_HTML = (Path(__file__).parent / "static" / "index.html").read_text(encoding="utf-8")


class CreateLink(BaseModel):
    url: str = Field(..., max_length=2048, examples=["https://github.com/emmy1472"])
    alias: str | None = Field(None, description="Optional custom code (3–32 letters, digits, - or _)", examples=["my-github"])

    @field_validator("url")
    @classmethod
    def valid_url(cls, v: str) -> str:
        v = v.strip()
        if not re.match(r"^https?://", v, re.I):
            v = "https://" + v
        parsed = urlparse(v)
        if parsed.scheme not in ("http", "https") or not parsed.netloc or "." not in parsed.netloc:
            raise ValueError("Enter a valid http(s) URL")
        return v

    @field_validator("alias")
    @classmethod
    def valid_alias(cls, v: str | None) -> str | None:
        if v is None or v.strip() == "":
            return None
        v = v.strip()
        if not CODE_RE.match(v):
            raise ValueError("Alias must be 3–32 characters: letters, digits, - or _")
        if v.lower() in RESERVED:
            raise ValueError("That alias is reserved")
        return v


class LinkOut(BaseModel):
    code: str
    url: str
    short_url: str
    clicks: int
    created_at: str


def create_app(store: LinkStore | None = None) -> FastAPI:
    app = FastAPI(
        title="Snip URL Shortener",
        version="1.0.0",
        description="Shorten links, use custom aliases and track clicks.",
    )
    app.state.store = store or store_from_env()

    def out(link: Link, request: Request) -> LinkOut:
        base = str(request.base_url).rstrip("/")
        return LinkOut(**link.__dict__, short_url=f"{base}/{link.code}")

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    async def home() -> str:
        return INDEX_HTML

    @app.get("/health", tags=["meta"])
    async def health() -> dict[str, str]:
        return {"status": "ok", "storage": type(app.state.store).__name__}

    @app.post("/api/links", response_model=LinkOut, status_code=201, tags=["links"])
    async def create_link(body: CreateLink, request: Request) -> LinkOut:
        host = request.url.hostname or ""
        if urlparse(body.url).hostname == host:
            raise HTTPException(400, "That URL is already a short link")
        if body.alias:
            try:
                return out(await app.state.store.create(body.alias, body.url), request)
            except CodeTaken:
                raise HTTPException(409, "That alias is already taken")
        for _ in range(5):
            code = "".join(secrets.choice(ALPHABET) for _ in range(6))
            try:
                return out(await app.state.store.create(code, body.url), request)
            except CodeTaken:
                continue
        raise HTTPException(503, "Could not generate a unique code, please retry")

    @app.get("/api/links/{code}", response_model=LinkOut, tags=["links"])
    async def get_link(code: str, request: Request) -> LinkOut:
        link = await app.state.store.get(code)
        if not link:
            raise HTTPException(404, "Link not found")
        return out(link, request)

    @app.get("/{code}", include_in_schema=False)
    async def follow(code: str):
        link = await app.state.store.get(code) if CODE_RE.match(code) else None
        if not link:
            return HTMLResponse(NOT_FOUND, status_code=404)
        await app.state.store.hit(code)
        return RedirectResponse(link.url, status_code=307)

    return app


NOT_FOUND = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Link not found · Snip</title>
<link rel=stylesheet href="https://cdn.jsdelivr.net/npm/@fontsource/instrument-serif@5/index.css">
<link rel=stylesheet href="https://cdn.jsdelivr.net/npm/@fontsource-variable/geist-mono@5/index.css">
<style>
:root{--paper:#f3f0e8;--ink:#1b1915;--mute:#8a8477;--signal:#b56a00}
@media(prefers-color-scheme:dark){:root{--paper:#131210;--ink:#ece7dc;--mute:#8d8679;--signal:#f0a640}}
body{margin:0;min-height:100vh;display:grid;place-items:center;background:var(--paper);color:var(--ink);text-align:center;padding:20px}
p{font-family:'Geist Mono Variable',monospace;font-size:12px;letter-spacing:.14em;color:var(--mute)}
h1{font-family:'Instrument Serif',Georgia,serif;font-weight:400;font-size:clamp(44px,9vw,72px);line-height:1;margin:8px 0 24px}
h1 em{color:var(--signal)}a{font-family:'Geist Mono Variable',monospace;font-size:13px;color:var(--ink)}
</style>
<div><p>404 · NO SUCH LINK</p><h1>This link went <em>nowhere</em>.</h1><a href="/">make a new one &rarr;</a></div>"""

app = create_app()
