# NEXORA API — Phase 1

Interactive docs: `/api/docs/` (Swagger) · `/api/redoc/` · machine-readable: `docs/openapi.yaml` (30 paths, validated with `--fail-on-warn`).

**Auth:** `Authorization: Bearer <access>` (access ≈ 15 min). Refresh tokens rotate; a used refresh token is blacklisted.
**Tenancy:** the company is derived from the token's user. **No endpoint takes a company id.**
**Errors:** `{"detail": "...", "code": "..."}` for auth/permission errors; `{"field": ["msg"]}` for validation; `404` for anything outside your tenant.
**Pagination:** `?page=&page_size=` (max 100) → `{count,next,previous,results}`.

## Public
| Method | Path | Notes |
|---|---|---|
| POST | `/auth/register-company/` | `company_name, first_name, last_name?, email, phone?, password` → 201. Role is always `owner`. Throttled 5/h/IP |
| POST | `/auth/login/` | `email, password` → `{access, refresh, user}`. 401 generic; 403 `email_not_verified` / `account_disabled` / `company_suspended` |
| POST | `/auth/token/refresh/` | `refresh` → new pair (rotation) |
| POST | `/auth/verify-email/` | `token` |
| POST | `/auth/resend-verification/` | `email` → always 200 |
| POST | `/auth/password-reset/` | `email` → always 200 |
| POST | `/auth/password-reset/confirm/` | `uid, token, new_password` (single-use; signs out all sessions; clears lock) |

## Authenticated (any role)
| Method | Path | Notes |
|---|---|---|
| GET/PATCH | `/auth/me/` | profile, `role`, `permissions[]`, `company` |
| POST | `/auth/logout/` | `refresh` (must belong to caller) |
| POST | `/auth/logout-all/` | bumps `token_version` |
| POST | `/auth/change-password/` | `old_password, new_password` → fresh token pair |

## Tenant endpoints (permission in brackets; others get 403)
| Method | Path | Permission |
|---|---|---|
| GET | `/company/` | company.view |
| PATCH | `/company/` | company.update |
| GET | `/users/` `?search=&role=&is_active=&ordering=` | users.view |
| GET | `/users/{id}/` | users.view |
| GET | `/users/summary/` | users.view |
| GET | `/users/assignable-roles/` | users.view |
| POST | `/users/` | users.create (role must be below yours) |
| PATCH | `/users/{id}/` | users.update (first_name, last_name, phone only) |
| POST | `/users/{id}/change-role/` | users.change_role |
| POST | `/users/{id}/deactivate/` · `/activate/` | users.deactivate |
| POST | `/users/{id}/resend-invitation/` | users.create |
| GET | `/audit-logs/` `?action=&action_prefix=&actor=&created_after=` | audit.view |

## Platform (Super Admin only)
`GET /platform/overview/` · `GET /platform/companies/` · `GET /platform/companies/{id}/` ·
`POST /platform/companies/{id}/suspend/` (`reason` required) · `POST …/activate/` · `GET /platform/audit-logs/`

## Role → permission matrix (source: `backend/apps/accounts/rbac.py`)
| Role | Permissions |
|---|---|
| Super Admin | none on tenant data (platform endpoints only) |
| Company Owner / Company Admin | all 8 (Admin cannot grant Admin/Owner or touch Owner/other Admins) |
| HR Manager | company.view, users.view |
| Finance / Sales / Inventory / Project Manager, Employee | company.view |
