# NEXORA — Enterprise Business Management Platform

Multi-tenant SaaS platform (Django REST + React/TypeScript + PostgreSQL).
**This repository currently contains Phase 1: the security and tenancy foundation.**
Business modules (HR, CRM, inventory, sales, finance, projects, …) are *not built yet* — see
[`DEVELOPMENT_STATUS.md`](DEVELOPMENT_STATUS.md) for exactly what exists and what does not.

## What Phase 1 delivers

- Company registration (creates a tenant + its Owner atomically)
- Custom user model, JWT access/refresh (rotation + blacklist), logout, log-out-everywhere
- Email verification, forgot/reset password, change password, invitation flow for new users
- 9 roles with granular RBAC and a rank hierarchy that prevents privilege escalation
- Backend-enforced tenant isolation (tenant derived from the authenticated user, never from the client)
- Company-scoped user management, company settings/branding (INR default currency, configurable)
- Immutable audit log, Super Admin platform endpoints (list / suspend / reactivate companies)
- Swagger/OpenAPI docs, React auth screens, role-aware dashboard, users, audit, settings, profile pages

## Stack

Python 3.12 · Django 5.2 · DRF · SimpleJWT · drf-spectacular · PostgreSQL 16 ·
React 18 · TypeScript · Vite · Tailwind 3 · TanStack Query · React Hook Form · Zod · Vitest

## Security model (short version)

| Concern | How it is enforced |
|---|---|
| Tenant resolution | `request.user.company` loaded from the DB by the auth class. No endpoint accepts a company id; query params, headers and body fields naming a company are ignored (tested). |
| Cross-tenant IDs | Querysets are filtered server-side (`TenantScopedMixin`); a foreign ID returns **404**, identical to a non-existent ID. Object-level `IsSameTenantObject` is a second layer. |
| RBAC | `apps/accounts/rbac.py` is the single source of truth. Views declare `permission_map`; **unmapped actions are denied**. The UI never hardcodes the matrix — it reads `permissions` from `/auth/me/`. |
| Privilege escalation | Users can only create/modify users **strictly below** their own rank, can't touch themselves, can't grant Owner/Super Admin. Enforced in services *and* DB constraints. |
| Super Admin | Role *and* `is_staff`/`is_superuser` required; DB `CHECK` makes it impossible to attach a Super Admin to a company or a tenant user to the role. Created only via `manage.py createsuperuser`. Holds **no** tenant permissions. |
| Sessions | JWT carries `token_version`. Password change/reset, deactivation and "sign out everywhere" bump it → all tokens die instantly. Role/company are re-read from the DB on every request. |
| Brute force | Per-account lockout (5 failures → 15 min, row-locked) + per-IP throttles. All credential failures return the same 401. |
| Enumeration | Reset/resend endpoints always return 200; login failures identical. |
| Audit | Append-only (ORM blocks update/delete), written in the same transaction as the change, secrets scrubbed. |
| Errors | Unhandled exceptions return a generic JSON 500; details go to server logs only. |

## Quick start

### Prerequisites
Python 3.12, Node 20+, PostgreSQL 14+.

### 1. Database
```bash
createuser --createdb --pwprompt nexora
createdb -O nexora nexora
```

### 2. Backend
```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env     # then set DJANGO_SECRET_KEY and POSTGRES_PASSWORD
python manage.py migrate
python manage.py createsuperuser      # platform operator (optional)
python manage.py runserver            # http://127.0.0.1:8000
```
Generate a secret: `python -c "import secrets; print(secrets.token_urlsafe(64))"`.

### 3. Frontend
```bash
cd frontend
npm install
npm run dev                            # http://localhost:5173  (proxies /api to :8000)
```

### 4. Try it
1. Open http://localhost:5173/register and create a company.
2. Verification email is **printed in the backend console** (dev uses the console email backend). Open the link.
   *(Shortcut for local dev only: set `EMAIL_VERIFICATION_REQUIRED=False` in `.env`.)*
3. Sign in → invite users from **Users** → check the **Audit log**.

> Demo seed data and demo accounts are **not** part of Phase 1 (planned for Phase 6). Nothing is pre-created.

## URLs
| | |
|---|---|
| Frontend | http://localhost:5173 |
| API base | http://127.0.0.1:8000/api/v1/ |
| Swagger UI | http://127.0.0.1:8000/api/docs/ |
| ReDoc | http://127.0.0.1:8000/api/redoc/ |
| OpenAPI file | `docs/openapi.yaml` |
| Health | http://127.0.0.1:8000/healthz/ |

## Tests
```bash
cd backend  && python -m pytest --cov=apps       # 365 tests, real PostgreSQL (needs CREATEDB on the DB user)
cd frontend && npm test && npm run build         # 17 tests, typecheck, production build
```
Lint: `cd backend && flake8 .`. Schema check: `python manage.py spectacular --validate --fail-on-warn`.

## Configuration
See `backend/.env.example` (every variable documented). Key ones: `DJANGO_SECRET_KEY`, `POSTGRES_*`,
`FRONTEND_URL`, `CORS_ALLOWED_ORIGINS`, `EMAIL_*`, `EMAIL_VERIFICATION_REQUIRED`, `TRUSTED_PROXY_COUNT`, `REDIS_URL`.
Production uses `DJANGO_SETTINGS_MODULE=config.settings.production` (fails at startup without a strong secret).

## Layout
```
backend/
  config/settings/{base,development,production,test}.py
  apps/common      base models (UUID, timestamps, TenantModel), TenantScopedMixin, throttles, error handler
  apps/companies   Company (tenant) + own-company & platform endpoints
  apps/accounts    User, RBAC, JWT auth, auth/user services, permissions, serializers, views
  apps/audit       immutable AuditLog + endpoints
  tests/           365 tests
frontend/src
  api/ contexts/ layouts/ routes/ components/ features/{auth,dashboard,users,settings,audit,platform}
docs/openapi.yaml
```

## Known limitations (Phase 1)
Read [`DEVELOPMENT_STATUS.md`](DEVELOPMENT_STATUS.md) → "Not done / caveats". Highlights: no browser/E2E testing was possible
in the build environment, Redis/Celery/Docker not exercised, avatar upload and per-company custom roles not implemented.

## Screenshots
Not captured — the build environment had no browser. Run the app locally to see the UI.
