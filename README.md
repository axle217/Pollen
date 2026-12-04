# pollen

**Doodle you can `curl`.** Anonymous group scheduling polls — no accounts, no trackers,
polls self-destruct — plus a REST API for companies that want scheduling inside their
own product. The web UI is free; the API is gated behind manually issued keys
(the "request a key" validation stage).

## The security model in one paragraph

There are no user accounts. Creating a poll yields two capability URLs: a **share link**
(anyone with it can vote) and an **admin link** (anyone with it controls the poll).
Tokens are 128-bit random strings; possession is authorization. The only credentials in
the database are hashed API keys belonging to integrators. Polls (and all votes) are
deleted automatically 180 days after creation — the database cleans itself.

## Run it

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
uvicorn app.main:app --reload
```

Open http://localhost:8000. Interactive API docs at `/docs`, key request form at `/request-key`.

Tests: `pytest`

### Or with Docker (includes Postgres)

```bash
docker compose up -d --build
docker compose exec app python manage.py issue you@example.com "my first key"
```

Serves on http://localhost:8000 backed by Postgres with a persistent volume.

For development, add the overlay that mounts your working tree into the
container with auto-reload — edit on the host, the stack serves it instantly:

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d
```

Override via environment: `POLLEN_PORT`, `POLLEN_BASE_URL` (set this to your
public URL in production), `POSTGRES_PASSWORD` (set this, period), and the
`POLLEN_*` settings below.

## Going live

On any Linux server with Docker (a €5/mo VPS is plenty), with your domain's
DNS A record pointed at it:

```bash
git clone https://github.com/axle217/Pollen && cd Pollen
cp .env.example .env        # set POLLEN_DOMAIN and POSTGRES_PASSWORD
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
docker compose exec app python manage.py issue you@example.com "owner key"
```

That's the whole deployment: Caddy obtains and renews Let's Encrypt
certificates automatically and proxies to the app; Postgres data and
certificates live in Docker volumes. Back up the `pgdata` volume
(`docker compose exec db pg_dump -U pollen pollen > backup.sql`) on a cron.

## Configuration (env vars)

| Variable | Default | Purpose |
|---|---|---|
| `POLLEN_DB` | `sqlite:///./pollen.db` | SQLAlchemy URL (use Postgres in production) |
| `POLLEN_BASE_URL` | `http://localhost:8000` | Used when building shareable links |
| `POLLEN_POLL_TTL_DAYS` | `180` | Poll lifetime before purge |
| `POLLEN_RATE_LIMIT_PER_HOUR` | `30` | Per-IP anonymous write limit (per process) |
| `POLLEN_SMTP_HOST` | *(empty)* | SMTP server; empty = log emails instead of sending |
| `POLLEN_SMTP_PORT` | `587` | SMTP port |
| `POLLEN_SMTP_USER` / `POLLEN_SMTP_PASSWORD` | *(empty)* | SMTP credentials (optional) |
| `POLLEN_SMTP_SECURITY` | `starttls` | `starttls`, `ssl`, or `none` |
| `POLLEN_MAIL_FROM` | `pollen@localhost` | From address |

When the creator provides an email, pollen sends exactly two messages: the
admin link on creation, and the final date (with `event.ics` attached) on
finalize. No other email, ever; the address is deleted with the poll.

## API

All endpoints need a key: `Authorization: Bearer plk_...`

```bash
# create a poll
curl -X POST http://localhost:8000/api/v1/polls \
  -H "Authorization: Bearer plk_..." -H "Content-Type: application/json" \
  -d '{"title": "Panel interview",
       "slots": [{"starts_at": "2026-12-15T10:00:00"},
                 {"starts_at": "2026-12-16T14:00:00"}],
       "webhook_url": "https://example.com/hooks/pollen"}'
# → public_url (give to participants), admin_url + admin_token (keep)

# read state                       GET    /api/v1/polls/{public_token}
# record a vote                    POST   /api/v1/polls/{public_token}/votes
# finalize a slot                  POST   /api/v1/polls/{admin_token}/finalize
# delete                           DELETE /api/v1/polls/{admin_token}
```

If `webhook_url` is set, pollen POSTs `{"event": "vote.created"|"poll.finalized", "poll": {...}}`
to it on every vote and on finalize (best effort, 5s timeout).

## Issuing API keys

Key requests land in the database via `/request-key`. Review and approve them by hand —
that's the point at this stage: every request is a market signal.

```bash
python manage.py requests                  # see who's asking, and for what
python manage.py issue dev@corp.com "Acme ATS"   # prints the key once
python manage.py keys
python manage.py revoke 3
```

Keys are stored as SHA-256 hashes; a leaked database leaks no keys.

## Deliberate non-features (v0)

- No edit/withdraw of a submitted vote.
- No billing — keys are free while validating demand; add Stripe when the asks are real.
- Rate limiting is in-memory per process; front it with a reverse proxy limiter in production.

## License

[AGPL-3.0-or-later](LICENSE) — self-host it, fork it, build on it; if you run a
modified version as a network service, you must offer its source to your users.
© 2026 axle217.
