# MBP E‑commerce

**A production‑shaped Pakistani motorbike‑parts store.**

Full‑stack e‑commerce platform: a **Django 6 + DRF** REST API (17 domain apps) and a
**React 19 + Vite 8** storefront organized with **Feature‑Sliced Design (FSD)**. JWT auth
with rotating refresh tokens, Redis‑backed two‑level cache, Celery workers, three Pakistani
payment gateways, three courier integrations with inbound webhooks, and a single typed
error envelope shared end‑to‑end.

[![CI](https://github.com/MDtech-code/MBP_ecommerce/actions/workflows/ci.yml/badge.svg)](https://github.com/MDtech-code/MBP_ecommerce/actions/workflows/ci.yml)

---

## Table of contents

- [Features](#features)
- [Tech stack](#tech-stack)
- [Architecture](#architecture)
- [Repository layout](#repository-layout)
- [Prerequisites](#prerequisites)
- [Quick start (Docker Compose)](#quick-start-docker-compose)
- [Local development (without Docker)](#local-development-without-docker)
- [HTTPS certificates (mkcert)](#https-certificates-mkcert)
- [Environment variables](#environment-variables)
- [Database & seeding](#database--seeding)
- [Common commands](#common-commands)
- [API surface](#api-surface)
- [Error envelope contract](#error-envelope-contract)
- [Testing](#testing)
- [CI](#ci)
- [Production notes](#production-notes)
- [Troubleshooting](#troubleshooting)

---

## Features

### Storefront

- Catalog with categories, brands, **bike‑model fitment** (compatible‑bikes M2M), search, filters, and pagination
- Product detail with gallery, specifications, stock state, and related products
- Cart (guest + authenticated), coupon attach/remove
- Checkout: address step → payment step, enforced by business guards
- Orders: list, detail, cancel, tracking
- Wishlist, verified‑purchase reviews with votes/moderation
- Auth: register, email verification, login/logout, password reset, **Google & Facebook social login**
- Security hub: change password, change email (OTP), account deletion, security OTP gate
- Profile, addresses (set default), dark/light theme

### Platform

- **Payments:** JazzCash, Easypaisa, SafePay, plus Cash‑on‑Delivery (COD routed through logistics, not the gateway registry)
- **Couriers:** PostEx, TCS, Leopards — outbound client registry + inbound webhook handlers; `self_delivery` handled manually (AWB entered in admin)
- **Notifications:** transactional email via Celery (verification, reset, welcome, order lifecycle) + in‑app notification models
- **Coupons / tax / returns (RMA) / analytics snapshots / recommendations (interaction logging)**
- **API docs:** OpenAPI via drf‑spectacular (Swagger UI + ReDoc); GraphQL endpoint scaffolded (`Query.me`)
- **Observability:** per‑request `X-Request-ID`, structured per‑app log files, optional Sentry

---

## Tech stack

| Layer | Choices |
|---|---|
| Backend | Python 3.12, Django 6, Django REST Framework, SimpleJWT, drf‑spectacular, Graphene‑Django |
| Async / cache | Celery 5 (Redis broker), django‑redis, custom two‑level cache (LocMem L1 → Redis L2) |
| Database | PostgreSQL 16 (`psycopg2-binary`) |
| Frontend | React 19, Vite 8, React Router 7, TanStack Query 5, Zustand 5 (+ immer), Apollo Client 4 |
| UI | Tailwind CSS 4, DaisyUI 5, lucide-react / react-icons |
| HTTP | Single axios instance — relative `/api/...` calls, Vite dev proxy, single‑flight token refresh |
| Tests | pytest + pytest‑django (backend), Vitest + Testing‑Library + MSW (frontend) |
| DevOps | Docker Compose, GitHub Actions CI, mkcert local HTTPS |

---

## Architecture

### Backend — six‑layer contract

Each domain app follows a strict dependency direction:

```
models.py  →  selectors/  →  services/  →  views.py  →  urls.py
   ↑              ↑             ↑
schema +      read-only     write transactions
invariants    queries       (no DRF/HTTP imports)
```

| Layer | Rule |
|---|---|
| **Models** | Schema + invariants only — no business flows |
| **Selectors** | Function‑per‑query, return QuerySet/model — reads only |
| **Services** | Transactional writes; no serializers, no DRF, no HTTP |
| **Serializers** | Validation + representation only |
| **Views** | Thin: permission → serializer → service/selector → response |
| **URLs** | `app_name` + namespaced includes |

Cross‑cutting foundation lives in `apps/core/`: unified exception handler, `ErrorCode`
registry, two‑level cache, request‑ID middleware, permissions, throttles, response mixin.

**Extension registries** (add a class + one dict line, zero changes elsewhere):

- `apps/accounts/auth_strategies/` — Google, Facebook
- `apps/payments/gateways/` — JazzCash, Easypaisa, SafePay (COD intentionally excluded)
- `apps/logistics/couriers/` + `apps/logistics/webhooks/` — PostEx, TCS, Leopards

### Frontend — Feature‑Sliced Design

```
app → pages → widgets → features → entities → shared
```

- **Alias‑only imports** (`@features/auth`, `@shared/api`, …) — one public `index.js` barrel per slice
- **Executable architecture rules:** `npm run lint:fsd` (`scripts/verify-fsd.js`) flags hierarchy violations, cross‑feature imports, deep imports, and relative cross‑layer leaks
- **Server state:** TanStack Query (stale 5 min, smart retries — no retry on 4xx)
- **Client state:** Zustand (devtools + immer)
- **Auth:** access token in memory/storage, refresh token in **httpOnly cookie**, single‑flight refresh queue on 401
- **Guards:** `GuestRoute`, `ProtectedRoute`, plus `CheckoutGuard` / `PaymentStepGuard` for checkout step order

---

## Repository layout

```
MBP_ecommerce/
├── .github/workflows/ci.yml     CI pipeline
├── docker-compose.yml           backend, frontend, celery, redis, db
├── backend/
│   ├── config/                  settings, urls, celery, logging, schema, asgi/wsgi
│   ├── apps/                    17 domain apps (see below)
│   ├── templates/emails/        email templates
│   ├── seed/                    data.py, seed_products.py, seed_cart.py, seed_all.py
│   ├── requirements.txt         pinned runtime deps
│   ├── requirements-test.txt    test/CI deps (includes requirements.txt)
│   ├── pytest.ini               DJANGO_SETTINGS_MODULE=config.test_settings
│   ├── Makefile                 runserver / celery / migrate helpers
│   ├── Dockerfile
│   └── .env.example
└── frontend/
    ├── src/
    │   ├── app/                 bootstrap, router, layouts, guards, providers
    │   ├── pages/               route-level pages
    │   ├── widgets/             header, footer, home, cart, product, profile, …
    │   ├── features/            auth, cart, order, reviews, profile, address, wishlist, filtering
    │   ├── entities/            user, product, category, cart, checkout
    │   └── shared/              api/, ui/, lib/, config/, assets/
    ├── config/aliases.ts        single source of truth for FSD aliases
    ├── scripts/verify-fsd.js    architecture linter
    ├── vite.config.ts           HTTPS + /api, /media, /graphql proxy
    ├── vitest.config.js         jsdom + scoped coverage gate
    ├── Dockerfile
    └── .env.example
```

**Backend apps (17):** `accounts`, `products`, `cart`, `orders`, `payments`, `logistics`,
`reviews`, `returns`, `wishlist`, `contact`, `coupons`, `tax`, `notifications`,
`recomendations`, `analytics`, `core`, `common`.

Mounted under `/api/`: `accounts`, `products`, `cart`, `orders`, `logistics`, `reviews`,
`returns`, `payments`, `wishlist`, `contact` — plus `/api/csrf/`, `/api/schema/`,
`/api/docs/`, `/api/redoc/`, `/graphql/`, `/admin/`.

---

## Prerequisites

| Tool | Version |
|---|---|
| Docker + Docker Compose | recent (Compose v2, `develop/watch` support) |
| *or* Python | 3.12 |
| *or* Node.js | 22+ (CI uses 22.22.3; frontend image uses 24) |
| *or* PostgreSQL / Redis | 16 / 7 |
| mkcert | for local HTTPS (see below) |

---

## Quick start (Docker Compose)

### 1. Generate HTTPS certificates

The stack runs over local HTTPS so secure cookies and CSRF behave like production.
See [HTTPS certificates](#https-certificates-mkcert).

### 2. Create environment files

Compose reads **`.env.docker`** files (gitignored — they are not in the repo):

```bash
cp backend/.env.example  backend/.env.docker
cp frontend/.env.example frontend/.env.docker
```

Edit at minimum: `SECRET_KEY`, `POSTGRES_*`, OAuth keys, gateway/courier credentials.
For Compose, set `POSTGRES_HOST=db` and `REDIS_URL=redis://redis:6379/0` in
`backend/.env.docker`.

### 3. Start the stack

```bash
docker compose up --build
```

| Service | Container | Port | Role |
|---|---|---|---|
| `backend` | `django_MBP_backend` | **8000** | Django (`runserver_plus` + TLS) |
| `frontend` | `react_MBP_frontend` | **5173** | Vite dev server (proxies `/api`, `/media`, `/graphql`) |
| `celery` | `celery_MBP_worker` | — | async email / webhook tasks |
| `redis` | `redis_MBP_cache` | 6379 | cache + Celery broker |
| `db` | `postgres_MBP_db` | 5432 | PostgreSQL 16 |

Compose uses `develop.watch` to sync source into containers and rebuild on
`requirements.txt` / `package.json` changes.

### 4. Migrate and seed

```bash
docker compose exec backend python manage.py migrate
docker compose exec backend python seed/seed_all.py
```

### 5. Open the app

- Storefront: `https://localhost:5173`
- API / Swagger: `https://localhost:8000/api/docs/`
- ReDoc: `https://localhost:8000/api/redoc/`
- Admin: `https://localhost:8000/admin/`
- GraphQL: `https://localhost:8000/graphql/`

---

## Local development (without Docker)

### Backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                # then edit values
python manage.py migrate
python manage.py runserver_plus \
  --cert-file ../certs/localhost.pem \
  --key-file ../certs/localhost-key.pem \
  0.0.0.0:8000
```

Or use the Makefile (from `backend/`):

```bash
make runserver     # HTTPS dev server on :8000
make migrate       # apply migrations
make shell         # django-extensions shell_plus
make celery        # worker (needs Redis)
make beat          # beat scheduler (no schedule configured yet)
```

### Frontend

```bash
cd frontend
npm ci
cp .env.example .env        # VITE_API_ORIGIN=https://localhost:8000
npm run dev                 # trusts ../certs/rootCA.pem via NODE_EXTRA_CA_CERTS
```

### Why HTTPS in dev?

Different ports = different origins. Refresh/CSRF cookies need `Secure` + `SameSite`
semantics, `CSRF_TRUSTED_ORIGINS` must match exactly, and CORS runs with credentials.
Serving plain HTTP locally hides cookie bugs until production — mkcert removes that risk.

---

## HTTPS certificates (mkcert)

Expected layout (repo root):

```
certs/
├── localhost.pem        leaf cert (SAN: localhost, 127.0.0.1)
├── localhost-key.pem    private key
└── rootCA.pem           exported mkcert root CA (trusted by Node/Python in Docker)
```

Generate:

```bash
# once per machine
mkcert -install

mkdir -p certs
mkcert -key-file certs/localhost-key.pem -cert-file certs/localhost.pem localhost 127.0.0.1

# export the root CA for Docker images + npm run dev
if   [ -f "$(mkcert -CAROOT)/rootCA.pem" ]; then cp "$(mkcert -CAROOT)/rootCA.pem" certs/rootCA.pem
elif [ -f "$(mkcert -CAROOT)/rootCA-key.pem" ]; then echo "export rootCA.pem from your trust store manually"; fi
```

`certs/` is gitignored. Both Dockerfiles `COPY certs/rootCA.pem` into the container trust
store (`update-ca-certificates`), and `npm run dev` sets `NODE_EXTRA_CA_CERTS` to it —
**without `rootCA.pem`, `docker compose build` and `npm run dev` will fail.**

The Vite dev server falls back to plain HTTP if `localhost-key.pem` is missing, but the
backend and proxy expect HTTPS.

---

## Environment variables

### Backend — `backend/.env` (or `backend/.env.docker`)

| Variable | Purpose |
|---|---|
| `SECRET_KEY` | Django secret (**required**, no default) |
| `DEBUG` | `True`/`False` (default `False`) |
| `ALLOWED_HOSTS` | comma‑separated host list |
| `CSRF_TRUSTED_ORIGINS`, `CORS_ALLOWED_ORIGINS` | exact origins incl. `https://localhost:5173` |
| `CORS_ALLOW_CREDENTIALS`, `CSRF_COOKIE_SECURE`, `SESSION_COOKIE_SECURE` | cookie security flags |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT` | database |
| `REDIS_URL` | cache + Celery broker (e.g. `redis://127.0.0.1:6379/0`) |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS` | SMTP |
| `FRONTEND_URL` | storefront origin used in emails/links |
| `SENTRY_DSN`, `SENTRY_ENVIRONMENT` | optional Sentry |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `FACEBOOK_APP_ID`, `FACEBOOK_APP_SECRET` | social login (**required**) |
| `JAZZCASH_*`, `EASYPAISA_*`, `SAFEPAY_*`, `PAYMENT_RETURN_URL`, `PAYMENT_WEBHOOK_BASE_URL` | payments |
| `POSTEX_*`, `TCS_*`, `LEOPARDS_*` + `*_WEBHOOK_SECRET` | couriers |
| `AWS_*` | optional S3 media storage |

> `config/settings.py` loads `backend/.env` via django-environ. Several keys
> (`SECRET_KEY`, `POSTGRES_*`, `GOOGLE_*`, `FACEBOOK_*`) have **no defaults** — Django
> cannot even import without them.

### Frontend — `frontend/.env`

| Variable | Purpose |
|---|---|
| `VITE_API_ORIGIN` | Vite proxy target — `https://localhost:8000` (local) or `https://backend:8000` (Docker) |
| `VITE_PUBLIC_API_URL` | optional browser‑direct API base (leave unset when same‑origin/proxied) |
| `VITE_GOOGLE_CLIENT_ID` | Google OAuth |
| `VITE_FACEBOOK_APP_ID` | Facebook login |

Browser code always calls **relative** `/api/...` URLs; only the Vite dev server talks to
`VITE_API_ORIGIN` (server‑side). `VITE_PUBLIC_API_ORIGIN` style values are unreachable
from the browser in Docker.

---

## Database & seeding

```bash
# apply migrations
python manage.py migrate

# create a superuser
python manage.py createsuperuser

# full seed (users → categories → brands → bike models → products → specs → coupons → carts)
python seed/seed_all.py
```

Seeder details (target DB switch, phases, required placeholder images in
`seed/images/`) are documented in [`backend/seed/README.md`](backend/seed/README.md).

**Recommended:** seed a throwaway database first (`TARGET_DB = "test_db"` in
`seed_products.py` / `seed_cart.py`), verify, then point at `default`.

---

## Common commands

### Backend

| Command | Where | What |
|---|---|---|
| `make runserver` | `backend/` | HTTPS dev server `:8000` |
| `make migrate` / `make makemigrations` | `backend/` | migrations |
| `make celery` / `make beat` | `backend/` | workers |
| `make shell` | `backend/` | `shell_plus` |
| `python seed/seed_all.py` | `backend/` | seed data |
| `python -m pytest` | `backend/` | test suite (`config.test_settings`) |

### Frontend (`frontend/`)

| Command | What |
|---|---|
| `npm run dev` | Vite dev server `:5173` (HTTPS if certs present) |
| `npm run dev:docker` | Docker variant (`--mode docker --host 0.0.0.0`) |
| `npm run build` | production bundle |
| `npm test` / `npm run test:watch` / `npm run test:coverage` | Vitest |
| `npm run lint` | ESLint |
| `npm run lint:fsd` | FSD architecture linter |
| `npm run preview` | preview production build |

---

## API surface

Base URL: `https://localhost:8000` (all JSON).

| Area | Prefix | Highlights |
|---|---|---|
| CSRF | `GET /api/csrf/` | sets CSRF cookie for mutating requests |
| Accounts | `/api/accounts/` | register, login, logout, token refresh, social auth, email verify/reset, profile, avatar, addresses, email change, delete account, security OTP |
| Products | `/api/products/` | categories, brands, bike models, product list/detail, reviews |
| Cart | `/api/cart/` | cart detail, items, clear, coupon apply/remove |
| Orders | `/api/orders/` | checkout, list, detail, cancel, tracking |
| Payments | `/api/payments/` | initiate/confirm online payments, webhooks, refunds |
| Logistics | `/api/logistics/` | shipments, courier webhooks, settlements |
| Reviews | `/api/reviews/` | CRUD, votes, moderation |
| Returns | `/api/returns/` | RMA requests |
| Wishlist | `/api/wishlist/` | wishlist items |
| Contact | `/api/contact/` | public contact form |
| Docs | `/api/docs/`, `/api/redoc/`, `/api/schema/` | Swagger UI, ReDoc, OpenAPI YAML |
| GraphQL | `/graphql/` | scaffolded (`Query.me`) |
| Admin | `/admin/` | Django admin |

**Auth:** `Authorization: Bearer <access>` (59 min lifetime). Refresh token is an
httpOnly cookie; `POST /api/accounts/token/refresh/` rotates it (`ROTATE_REFRESH_TOKENS`
+ blacklist). Default DRF permission is `IsAuthenticated` — public endpoints opt out
explicitly.

**Throttling:** `anon`/`user` = 1000/hour; `register_email` = 3/day.

---

## Error envelope contract

Every response — success **and** error — uses one envelope. The frontend branches on
`errors.code`, never on message strings.

```jsonc
{
  "success": false,
  "message": "Unable to log in with provided credentials.",
  "data": null,
  "errors": {
    "code": "validation_error",          // family (ErrorCode.*)
    "fields": {                          // field-level, or null
      "email": { "message": "…", "code": "email_already_exists" }
    },
    "non_fields": {                      // domain/system, or null
      "category": "domain",              // validation | domain | system | unexpected
      "message": "…",
      "code": "email_not_verified",
      "extra": null
    }
  },
  "meta": { "request_id": "…" }          // injected by RequestIDMiddleware
}
```

Success:

```jsonc
{
  "success": true,
  "message": "Request successful",
  "data": { },
  "errors": null,
  "meta": { "request_id": "…" }
}
```

Rules (enforced in `apps/core`):

- All machine-readable error codes live in `apps/core/error_codes.py` (`ErrorCode`) —
  values are a **public API**; changing one is a breaking change for the frontend.
- `exc.internal` context is **never** serialized into a response (logged only).
- Every response carries `X-Request-ID` / `meta.request_id` for log correlation.

Frontend mirrors of this contract: `shared/api/transformers.js` (`extractResponse`,
`normalizeError`, pagination helpers) and `shared/api/error-codes.js`.

---

## Testing

### Backend (pytest)

```bash
cd backend
pip install -r requirements-test.txt
python -m pytest                          # uses config.test_settings
python -m pytest apps/core/tests/test_foundation.py -v
```

Markers (see `pytest.ini`): `unit`, `integration`, `slow`, `redis_integration`
(the Redis lane needs `config.test_redis_settings` + a dedicated Redis DB 15).

### Frontend (Vitest)

```bash
cd frontend
npm test                 # run once
npm run test:watch       # watch mode
npm run test:coverage    # coverage (scoped thresholds)
```

MSW-based API mocking lives in `src/app/config/test/`.

### Architecture lint

```bash
npm run lint:fsd         # FSD hierarchy / cross-feature / deep-import rules
npm run lint             # ESLint
```

---

## CI

`.github/workflows/ci.yml` — runs on push/PR to `develop` and `master`:

| Job | What it verifies |
|---|---|
| `test` | Python 3.12, `requirements-test.txt`, backend pytest suite |
| `redis-integration` | cache suite against Redis (`config.test_redis_settings`) |
| `frontend-test` | Node 22, `npm ci`, `npm test`, production `npm run build` (resolves every FSD alias) |

A green pipeline means dependencies install and the bundle builds; it does **not** yet
mean full behavioural coverage. Lint (`npm run lint`, `npm run lint:fsd`) and the
per‑file coverage gate are intentionally not wired in until they pass — enable each in
the PR that makes it green.

---

## Production notes

The Compose file in this repo is a **development** stack (`runserver_plus`, Vite dev
server, bind‑mounted source). For production:

1. **WSGI:** run Gunicorn behind TLS‑terminating reverse proxy (nginx/Caddy/ALB):

   ```bash
   gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3
   ```

   `whitenoise` already serves compressed/manifest static files
   (`CompressedManifestStaticFilesStorage`). Collect first:

   ```bash
   python manage.py collectstatic --noinput
   python manage.py migrate
   ```

2. **Env:** `DEBUG=False`, real `SECRET_KEY`, tight `ALLOWED_HOSTS` /
   `CSRF_TRUSTED_ORIGINS` / `CORS_ALLOWED_ORIGINS`, `*_COOKIE_SECURE=True`.
3. **Media:** local `FileSystemStorage` by default — configure the `AWS_*` variables or
   mount a shared volume/CDN before multi‑node deploys.
4. **Async:** run `celery -A config worker` (and `beat` if you add a schedule) as
   supervised processes; broker = production Redis.
5. **Database:** PostgreSQL 16; schedule `pg_dump` backups (dump paths are gitignored —
   wire your own automation).
6. **Secrets:** never commit `.env` / `.env.docker`; use your orchestrator’s secret store.
7. **Webhooks:** courier/payment webhook URLs must be publicly reachable over HTTPS and
   verified with the matching `*_WEBHOOK_SECRET`.

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| `docker compose build` fails on `COPY certs/rootCA.pem` | Export the mkcert root CA → `certs/rootCA.pem` ([certificates](#https-certificates-mkcert)) |
| `npm run dev` certificate / `DEPTH_ZERO_SELF_SIGNED_CERT` errors | Install mkcert root CA; ensure `NODE_EXTRA_CA_CERTS=../certs/rootCA.pem` (the `dev` script sets it) |
| Django won't start: missing env key | Copy `backend/.env.example` → `backend/.env` (or `.env.docker`) and fill `SECRET_KEY`, `POSTGRES_*`, `GOOGLE_*`, `FACEBOOK_*` |
| `db` healthcheck never passes in Compose | Healthcheck runs `pg_isready -U postgres` — set `POSTGRES_USER=postgres` in `backend/.env.docker`, or adjust the healthcheck |
| CORS / CSRF failures | Origins must match **exactly** (scheme + host + port), e.g. `https://localhost:5173`; cookies require HTTPS + `CORS_ALLOW_CREDENTIALS=True` |
| Vite proxy `CERT_HAS_EXPIRED` / handshake errors | Regenerate certs with mkcert; rebuild containers so the new CA is in the trust store |
| `pip install -r requirements.txt` decode errors | The file may be UTF‑16 (PowerShell `>` redirect): convert to UTF‑8 — `iconv -f UTF-16 -t UTF-8 requirements.txt > requirements.tmp && mv requirements.tmp requirements.txt` |
| Celery tasks never run | Start the worker: `docker compose up celery` or `make celery`; confirm `REDIS_URL` points at a live Redis |
| 401s after idle period | Access token expired (59 min) — client auto‑refreshes via httpOnly cookie; a hard logout means the refresh token was rotated/blacklisted or cookies were blocked |
| Port already in use | Backend `:8000`, frontend `:5173`, Postgres `:5432`, Redis `:6379` |

---

## License

No license file is included in this repository yet — add one (MIT, proprietary, …) before
publishing or accepting external contributions.
