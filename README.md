# snip: URL Shortener API

[![tests](https://github.com/emmy1472/url-shortener-api/actions/workflows/tests.yml/badge.svg)](https://github.com/emmy1472/url-shortener-api/actions/workflows/tests.yml)

**Live demo → [snip-emmy.vercel.app](https://snip-emmy.vercel.app)** · **API docs → [snip-emmy.vercel.app/docs](https://snip-emmy.vercel.app/docs)**

A REST API for shortening links, built with **FastAPI** on serverless Python. It supports custom aliases and atomic click counting, and comes with a small frontend.

![Screenshot](docs/screenshot.jpg)

## Features

- `POST /api/links` creates a short link with a random 6-character code or a **custom alias**
- `GET /{code}` sends you to the original URL and **counts the click** (an atomic SQL update, so it's safe under concurrent requests)
- `GET /api/links/{code}` returns the link's details and click count
- **Validation:** only http(s) URLs (adds `https://` if it's missing), alias format rules, reserved words, and no shortening of links that are already short
- Auto-generated **OpenAPI / Swagger docs** at `/docs`
- **16 pytest tests**, run on every push with GitHub Actions

## Example

```bash
curl -X POST https://snip-emmy.vercel.app/api/links \
  -H "Content-Type: application/json" \
  -d '{"url": "https://github.com/emmy1472", "alias": "emmy"}'
```

```json
{ "code": "emmy", "url": "https://github.com/emmy1472", "short_url": "https://snip-emmy.vercel.app/emmy", "clicks": 0, "created_at": "..." }
```

## Tech stack

| | |
|---|---|
| API | Python, FastAPI, Pydantic v2 |
| Database | Supabase Postgres (through its REST API), with Row Level Security and a `SECURITY DEFINER` function for click counts |
| Testing / CI | pytest, GitHub Actions |
| Hosting | Vercel (serverless Python) |

### Design

The frontend looks like a **developer terminal**, because the product is an API: phosphor green on near-black, JetBrains Mono everywhere, a `$ snip <url> --as <alias>` prompt, responses printed like CLI output (`201 Created 40ms`), your links shown like `ls`, the API reference written as `--help`, and a live health check in a tmux-style status bar. Even the 404 page is terminal output.

## Run it locally

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn app:app --reload     # http://localhost:8000
pytest -q
```

Without the `SUPABASE_*` environment variables, the app uses the in-memory store.

## What I'd add next

- Rate limiting per IP
- Link expiry and QR codes
- Click analytics by day, country and referrer
