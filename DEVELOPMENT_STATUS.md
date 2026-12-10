# DEVELOPMENT_STATUS — NEXORA

**Current phase:** 1 of 6 — Foundation. **Phase 2 has NOT been started**, per instruction.
**Last verified:** 2026-11-27 in the build sandbox (Ubuntu 24, Python 3.12.3, Node 22, **PostgreSQL 16.15**).

## Verification results (actually executed)
| Check | Result |
|---|---|
| `makemigrations --check` | No changes detected; migrations applied cleanly to PostgreSQL 16 |
| Backend tests (`pytest`, real PostgreSQL, fresh DB) | **365 passed, 0 failed**, 98% line coverage of `apps/` |
| Backend lint (`flake8`) | clean |
| OpenAPI (`spectacular --validate --fail-on-warn`) | valid, 30 paths, 0 warnings |
| `check --deploy` with production settings | no issues |
| Frontend typecheck (`tsc --noEmit`) | clean |
| Frontend tests (Vitest + RTL) | **17 passed, 0 failed** |
| Frontend production build | succeeds |
| Live integration (Django + Vite dev proxy, via curl) | register → verify → login → scoped reads → refresh rotation → replayed-refresh 401 → owner blocked from `/platform/` (403): all as expected |

Backend tests by file: tenant_isolation 86 · user_management 53 · platform_super_admin 47 · authentication 40 · rbac_and_models 32 ·
registration_and_verification 28 · company_settings 27 · audit 20 · password_flows 17 · security_surface 15.

## Implemented (your 15 Phase-1 items)
1. Modular Django architecture (`common`, `companies`, `accounts`, `audit`; service layer; split settings) — **done**
2. PostgreSQL config (env-driven; tests run on real Postgres) — **done**
3. Custom User model (UUID PK, DB constraints) — **done**
4. Company registration + multi-tenant architecture (shared DB, tenant FK, `TenantModel` base for later phases) — **done**
5. Backend tenant isolation (server-resolved tenant, scoped querysets, 404-on-foreign-ID, object-level check) — **done**
6–7. RBAC with all 9 roles, permission matrix, rank hierarchy — **done**
8. JWT access/refresh, rotation, blacklist, token-version revocation — **done**
9. Registration, login, logout (+all devices), email verification, password reset, change password — **done**
10. Company-specific user management (invite, edit, change role, deactivate/activate, resend invite, filters/search/pagination) — **done**
11. Custom DRF permissions (`IsTenantUser`, `HasPermission` fail-closed, `IsSameTenantObject`, `IsSuperAdmin`) — **done**
12. Tenant-scoped querysets + object-level authorization — **done**
13. Audit logging (immutable, atomic with changes, secret-scrubbing, IP capture with proxy-spoof protection) — **done**
14. Migrations — **done** (3 app migrations, consistent)
15. Security & isolation tests — **done** (ID manipulation, header/param tampering, SQLi probes, role escalation, unauthenticated access to *every* endpoint, authorization matrix, token forgery incl. `alg:none`, replay, etc.)

Deliverables: React auth screens (login, register, verify, forgot, reset), role-aware dashboard (tenant + platform), Users, Company settings, Audit log, Profile, Platform companies; Swagger/ReDoc; README; this file; TODO.md.

## Bugs found and fixed by the tests during this phase
- Failed logins returned **403 instead of 401** (DRF downgrades `AuthenticationFailed` when a view has no authenticators) → public views now declare `WWW-Authenticate`.
- Password-validation errors on change/reset weren't keyed by field → fixed (frontend maps them to inputs).
- An audit-isolation test was passing vacuously (tenant A had no events) → rewritten and made meaningful.
- Machine-readable `code` (e.g. `email_not_verified`) was missing from error bodies → added.

## Not done / caveats (please read)
- **No browser testing.** The sandbox had no browser, so the UI was verified by component tests, typecheck, build and API calls through the dev proxy — **not visually reviewed or E2E-tested**. Layout/dark-mode/mobile polish is unverified. No screenshots exist.
- **Not exercised:** Redis (cache falls back to per-process memory unless `REDIS_URL` is set — then throttle counters are per-worker; the DB-backed account lockout is unaffected), Celery (emails are sent synchronously), real SMTP, Docker/Nginx/Gunicorn behind HTTPS. Docker/CI files are Phase 6.
- Dev emails go to the console; no real email provider was tested.
- **Not implemented in Phase 1:** profile-picture upload, per-company custom roles, a user belonging to multiple companies, ownership transfer, Postgres row-level security, 2FA, social login. Frontend uses hand-built components (no Material UI).
- **Known trade-offs:** refresh token lives in `sessionStorage` (XSS exposure; HttpOnly-cookie refresh is a possible hardening); registration reveals whether an email is already registered (throttled to 5/h/IP); password-reset request has a small timing difference for existing accounts (email send is synchronous — Celery in Phase 4 removes it); locked accounts get the generic 401 (UX cost: users must reset the password to unlock early); Swagger/ReDoc/schema are public by design (restrict at the proxy if undesired).
- Dashboard "Team" numbers and all lists come from real DB queries; no hardcoded statistics. Business KPIs (revenue, orders…) don't exist yet because those modules don't.
- No concurrency/load testing beyond row-locking in lockout and user-state changes.
- Demo seed data / demo accounts: not created (Phase 6).

## Run it
See README.md → Quick start.
