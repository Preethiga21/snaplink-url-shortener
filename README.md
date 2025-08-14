# SnapLink — Minimal URL Shortener (Flask + SQLite)

A clean, single-file Flask app with a modern web UI to shorten URLs. Includes QR codes, basic stats, and a simple JSON API. Ships with Docker support.

## Features
- Shorten URLs to `http://127.0.0.1:<port>/<code>`
- Redirects short links to the original URL
- Stores mappings in **SQLite** (file-based persistence)
- **Custom alias** support (e.g., `/mybrand`)
- **QR code** image for each short link
- **Click count** and **last accessed** timestamp
- Minimal **JSON API** for programmatic use
- Clean UI via Tailwind (CDN) + accessible components
- Dockerfile for one-command start

## Quick Start (Local)

```bash
# 1) Create a virtualenv (optional but recommended)
python -m venv .venv && source .venv/bin/activate  # Windows: .venv\Scripts\activate

# 2) Install deps
pip install -r requirements.txt

# 3) Run
python app.py
# Visit http://127.0.0.1:5000
```

## Docker (One-Command Start)

```bash
docker build -t snaplink .
docker run --rm -p 5000:5000 -e SECRET_KEY=$(python - <<<'import secrets; print(secrets.token_hex(16))') snaplink
# Now open http://127.0.0.1:5000
```

## API

### Create short link
```bash
curl -X POST http://127.0.0.1:5000/api/shorten \
  -H "Content-Type: application/json" \
  -d '{"long_url":"https://example.com/some/long/path","custom_code":"myalias"}'
```

### Expand
```bash
curl http://127.0.0.1:5000/api/expand/myalias
```

## Project Structure
```
.
├── app.py            # Flask app (single-file, embeds templates)
├── requirements.txt  # Flask + Gunicorn
├── Dockerfile        # Container setup
└── README.md
```

## Deployment Hints (Public URL)
- **Render**: Create a new Web Service, build from this repo, start command `gunicorn -w 3 -b 0.0.0.0:$PORT app:app`.
- **Railway/Fly.io**: Similar; expose port `$PORT`. Persist `data.db` on a volume if you need durability.
- **Replit** / **Codespaces**: Just run `python app.py` and expose port 5000.

> Note: SQLite is perfect for demos and small projects. For heavier traffic or multiple replicas, use Postgres and swap the DB helpers accordingly.

## Security Notes
- This demo has no auth/rate-limits. For production, add: rate limiting, spam protection, link validation/blacklist, and HTTPS-only cookies.
