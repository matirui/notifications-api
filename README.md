# THC: Notifications API

A REST API to send notifications by email, SMS and web push, with a React front end.
Each user registers, logs in with a JWT and manages only their own notifications.

[![CI](https://github.com/matirui/thc/actions/workflows/ci.yml/badge.svg)](https://github.com/matirui/thc/actions/workflows/ci.yml)
[![Coverage Status](https://coveralls.io/repos/github/matirui/thc/badge.svg?branch=main)](https://coveralls.io/github/matirui/thc?branch=main)

## Features

- **Users:** register, log in (OAuth2 password flow, JWT), update profile, change password, and reset a forgotten password by email.
- **Notifications:** create, list, edit and delete. Each user sees only their own.
- **Channels:**
  - **Email:** validates the recipient address and sends subject and text over SMTP.
  - **SMS:** validates an Argentine phone number (stored as E.164), limits the text to 160 characters and sends it with Twilio.
  - **Push:** sends title, body and an optional link to every browser the user subscribed (Web Push with VAPID keys).
- **Status tracking:** every notification is `pending`, `delivered` or `failed`. A failed one keeps its error and can be edited and retried.
- **Logging:** every send attempt and its result is logged.
- **Front end:** login, registration, password reset, a table of notifications with edit and retry actions, and push subscription.

## Technology

| Layer | Stack |
|---|---|
| API | Python 3.14, FastAPI, Pydantic 2 |
| Database | PostgreSQL 18, SQLAlchemy 2 (async, asyncpg), Alembic |
| Auth | JWT (PyJWT), Argon2 password hashing (pwdlib) |
| Channels | aiosmtplib, Twilio, pywebpush |
| Tests and lint | pytest, Ruff |
| Front end | React 19, TypeScript, Vite, Tailwind CSS 4, daisyUI 5 |
| Tooling | uv, Docker Compose |

## Prerequisites

- Docker with Compose
- [uv](https://docs.astral.sh/uv/)
- Node.js and npm
- An SMTP account, a Twilio account and a VAPID key pair, only to really deliver messages. Tests don't need them.

## Installation

### 1. Environment

Create `app/.env`:

```dotenv
DB_URL=postgresql+asyncpg://thc:thc@localhost:5432/thc

POSTGRES_DB=thc
POSTGRES_USER=thc
POSTGRES_PASSWORD=thc

SECRET_KEY=<a random string of at least 32 characters>

MAIL_SERVER=<smtp host>
MAIL_USERNAME=<smtp user>
MAIL_PASSWORD=<smtp password>

TWILIO_ACCOUNT_SID=<sid>
TWILIO_AUTH_TOKEN=<token>
TWILIO_FROM_NUMBER=<twilio number>

VAPID_PUBLIC_KEY=<public key>
VAPID_PRIVATE_KEY=<private key>
```

Optional variables, with their defaults, are in `app/config/settings.py`. For example, `FRONTEND_URL` is the base of the password reset link.

### 2. Database

```bash
cd app
docker compose up -d
uv run alembic upgrade head
```

On its first start, the container also creates the `thc_test` database used by the tests.

### 3. API

```bash
cd app
uv run fastapi dev main.py
```

The API runs on http://127.0.0.1:8000, with Swagger at http://127.0.0.1:8000/docs.

### 4. Front end

```bash
cd front
npm install
npm run dev
```

Vite serves the app on http://localhost:5173 and forwards `/api/v1` to the API.

### Tests

```bash
cd app
uv run pytest
```

The tests run against the `thc_test` database. Each test runs inside a transaction that is rolled back at the end. Senders are replaced by a fake, so no email, SMS or push is sent.

## Routes

All routes are under `/api/v1`. "Auth" means a `Bearer` token is required.

| Method | Route | Auth | Description |
|---|---|---|---|
| POST | `/users` | | Register |
| POST | `/users/token` | | Log in, returns a JWT |
| GET | `/users/me` | ✔ | Current user |
| PATCH | `/users` | ✔ | Update the current user |
| PATCH | `/users/me/change-password` | ✔ | Change password |
| POST | `/users/forgot-password` | | Email a reset link |
| POST | `/users/reset-password` | | Set a new password with the reset token |
| GET | `/notifications` | ✔ | List my notifications |
| POST | `/notifications` | ✔ | Create a notification and send it in the background |
| PATCH | `/notifications/{id}` | ✔ | Edit a pending or failed notification |
| DELETE | `/notifications/{id}` | ✔ | Delete a notification |
| POST | `/notifications/{id}/retry` | ✔ | Resend a failed notification |
| GET | `/notifications/vapid-public-key` | ✔ | Public key for push subscription |
| POST | `/notifications/subscribe-to-push` | ✔ | Save a browser push subscription |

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

A queue (Celery, RQ, etc.) would survive restarts and scale to several workers, but it adds a broker and a worker process. For this challenge, background tasks were enough.

### Error boundary

Senders raise errors or return a `SendResult`. The background task is the only place that catches every exception: it logs it and marks the notification as `failed` with the error message. One failing push device doesn't stop delivery to the user's other devices.

### Status rules

- A notification can be edited only while it is `pending` or `failed`. A delivered one is history.
- Its channel can't change, because the payload belongs to the channel.
- Only a `failed` notification can be retried. Otherwise the API returns `409 Conflict`.
- Editing doesn't resend. To resend a failed notification after fixing it, call retry.

### Partial updates

`PATCH` merges the new payload into the stored one with `exclude_unset`. Fields the client didn't send are kept, and fields sent as `null` are cleared.

### Enums stored as VARCHAR

`channel` and `status` are Python enums stored as `VARCHAR` (`native_enum=False`) instead of PostgreSQL `ENUM` types. Adding a channel then needs no database migration.

### Privacy

Another user's notification returns `404`, not `403`, so the API doesn't reveal which ids exist. "Forgot password" answers the same whether or not the email is registered. Reset tokens are stored hashed and expire.

## Possible improvements

- Pagination on the notification list.
- A real queue with automatic retries and backoff.
- Lock a notification while it is sending, to avoid double sends.
- Delete push subscriptions that the push service reports as expired (404/410), and avoid duplicates.
- Show a message in the front end when the user denies push permission.
- Dependabot for the pinned GitHub Actions (weekly, grouped, with a cooldown and no auto-merge). Today they are updated by hand.
