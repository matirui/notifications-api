# THC: Notifications API

A REST API to send notifications by email, SMS and web push, with a React front end.
Each user registers, logs in with a JWT and manages only their own notifications.

[![CI](https://github.com/matirui/notifications-api/actions/workflows/ci.yml/badge.svg)](https://github.com/matirui/notifications-api/actions/workflows/ci.yml)
[![Coverage Status](https://coveralls.io/repos/github/matirui/notifications-api/badge.svg?branch=main)](https://coveralls.io/github/matirui/notifications-api?branch=main)

**Live demo:** https://thc-matias.duckdns.org (Swagger at [/docs](https://thc-matias.duckdns.org/docs)). It runs on demand, so it may be offline.

## Features

- **Users:** register, log in (OAuth2 password flow, JWT), update profile, change password, and reset a forgotten password by email.
- **Notifications:** create, list, edit, delete and retry. Each user sees only their own.
- **Channels:**
  - **Email:** validates the recipient address and sends subject and text over SMTP.
  - **SMS:** validates an Argentine phone number (stored as E.164), limits the text to 160 characters and sends it with Twilio.
  - **Push:** sends title, body and an optional link to every browser the user subscribed (Web Push with VAPID keys).
- **Status tracking:** every notification is `pending`, `delivered` or `failed`, and every send attempt is logged.
- **Front end:** React app for all of the above, including push subscription.

## Technology

| Layer | Stack |
|---|---|
| API | Python 3.14, FastAPI, Pydantic 2 |
| Database | PostgreSQL 18, SQLAlchemy 2 (async, asyncpg), Alembic |
| Auth | JWT (PyJWT), Argon2 password hashing (pwdlib) |
| Channels | aiosmtplib, Twilio, pywebpush |
| Tests and lint | pytest, pytest-cov, Ruff, ESLint |
| Front end | React 19, TypeScript, Vite, Tailwind CSS 4, daisyUI 5 |
| Tooling | uv, Docker Compose |
| CI | GitHub Actions, Coveralls |
| Deployment | AWS EC2, Caddy (HTTPS with Let's Encrypt), DuckDNS |

## Quick start

Requires Docker with Compose, `openssl` and `envsubst` (part of gettext; on macOS, `brew install gettext`).

```bash
./run.sh
```

The first run creates `.env` from `.env.example`, with random secrets and a fresh VAPID key pair. Then it builds and starts the database, the API and Caddy.

- App: https://localhost (Caddy uses a local certificate, so the browser shows a warning)
- Swagger: https://localhost/docs
- Stop: `docker compose down`

Push works out of the box. To really send email and SMS, fill the `MAIL_*` and `TWILIO_*` values in `.env` and run `./run.sh` again.

## Tests

With Docker and [uv](https://docs.astral.sh/uv/):

```bash
./test.sh
```

It starts a throwaway PostgreSQL on port 5433, runs pytest with coverage and removes the container. Extra arguments go to pytest, for example `./test.sh -k login`.

Each test runs inside a transaction that is rolled back at the end. Senders are replaced by a fake, so no email, SMS or push is sent.

## Development setup

Requires Docker with Compose, [uv](https://docs.astral.sh/uv/), and Node.js with npm.

Create `app/.env` with at least:

```dotenv
DB_URL=postgresql+asyncpg://thc:thc@localhost:5432/thc
POSTGRES_DB=thc
POSTGRES_USER=thc
POSTGRES_PASSWORD=thc
SECRET_KEY=<at least 32 random characters>
TWILIO_ACCOUNT_SID=<sid>
TWILIO_AUTH_TOKEN=<token>
TWILIO_FROM_NUMBER=<twilio number>
VAPID_PUBLIC_KEY=<public key>
VAPID_PRIVATE_KEY=<private key>
```

The other variables and their defaults are in `app/config/settings.py`.

```bash
cd app
docker compose up -d              # PostgreSQL, plus the thc_test database
uv run alembic upgrade head
uv run fastapi dev main.py        # http://127.0.0.1:8000/docs

cd ../front
npm install
npm run dev                       # http://localhost:5173, proxies /api/v1 to the API
```

With the database up, `uv run pytest --cov` in `app/` runs the tests against `thc_test`.

## Deployment

The demo runs on a single AWS EC2 instance (t4g.small, Ubuntu, ARM) with the same `compose.yml`:

```
Internet ──HTTPS──> Caddy ─┬─ /api/v1, /docs, /redoc, /openapi.json ──> FastAPI ──> PostgreSQL
                           └─ everything else ──> built React app
```

- Front end and API share one domain, so there is no CORS to configure and one Let's Encrypt certificate (for the DuckDNS domain) covers both.
- Only Caddy publishes ports. The API (non-root, runs migrations on start) and the database are reachable only inside the Compose network.
- PostgreSQL runs in a container instead of RDS: for a demo, a managed database would cost as much as the whole server. Its environment file lives only on the server.

`./deploy.sh` connects over SSH, pulls `main`, rebuilds the changed images and restarts them. `DEPLOY_HOST` and `DEPLOY_KEY` override the default host and SSH key.

## Technical decisions

### Structure by domain

The code is split by domain (`users/`, `notifications/`) instead of by layer. Each domain has its own `router`, `schemas`, `models` and `service`, so everything about a feature lives in one folder. Shared configuration (settings, database, auth, logging) is in `config/`.

### Channels: Strategy pattern

Every channel is a `NotificationSender` (an abstract class with one `send` method), and `SENDERS` maps each channel to its sender. The service only calls `send_notification`, which looks up the sender in that map. It never asks which channel it is handling.

To add a channel:

1. Add a value to `Channel`.
2. Add its payload schema and add it to the `NotificationCreate` union.
3. Write a `NotificationSender` subclass.
4. Register it in `SENDERS`.

The service, the router and the existing senders stay untouched. A dict was chosen over a decorator-based registry because it is explicit: every channel is visible in one place.

### Validation per channel

Each channel has its own request schema, and Pydantic picks one by the `channel` field. Invalid recipients or payloads are rejected with a 422 before anything is saved. The payload is stored as JSON, so a new channel needs no new columns.

### Sending in the background

The API saves the notification as `pending`, answers right away and sends it with FastAPI's `BackgroundTasks`. The task opens its own database session, because the request's session is already closed by then.

It is also the only place that catches every exception: it logs it and marks the notification as `failed` with the error. One failing push device doesn't stop delivery to the others.

A queue (Celery, RQ, etc.) would survive restarts and scale to several workers, but it adds a broker and a worker process. For this challenge, background tasks were enough.

### CI

GitHub Actions runs two jobs on every push and pull request: Ruff and pytest against a PostgreSQL service container, with coverage sent to Coveralls; and ESLint plus the production build of the front end. Every action is pinned to a commit SHA, and the workflow token is read-only.

### Other details

- Only `pending` or `failed` notifications can be edited, and the channel can't change. Only a `failed` one can be retried (otherwise `409`); editing doesn't resend.
- `PATCH` merges the payload with `exclude_unset`: fields not sent are kept, fields sent as `null` are cleared.
- `channel` and `status` are stored as `VARCHAR`, not PostgreSQL `ENUM`, so a new channel needs no migration.
- Another user's notification returns `404`, not `403`. "Forgot password" answers the same whether or not the email exists. Reset tokens are stored hashed and expire.

## Possible improvements

- Pagination on the notification list.
- A real queue with automatic retries and backoff.
- Lock a notification while it is sending, to avoid double sends.
- Delete push subscriptions that the push service reports as expired (404/410), and avoid duplicates.
- Show a message in the front end when the user denies push permission.
- Continuous deployment from GitHub Actions, with OIDC to AWS (no stored keys) and SSM Run Command (no open SSH port).
- Managed database (RDS) with automatic backups.
- Dependabot for the pinned GitHub Actions (weekly, grouped, with a cooldown and no auto-merge). Today they are updated by hand.
