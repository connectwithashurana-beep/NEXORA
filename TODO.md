# TODO

## Next: Phase 2 — Core business (blocked until Phase 1 is accepted)
- [ ] `employees` app: Department, Employee (inherit `TenantModel`; ID generation; salary info) + RBAC perms `hr.*`
- [ ] `attendance`, `leave_management` (check-in/out, leave balances, approval workflow)
- [ ] `crm`: customers, leads, pipeline stages, follow-ups, interactions
- [ ] `inventory`: products, categories, warehouses, atomic stock transactions (select_for_update), no negative stock unless company setting allows
- [ ] Extend `rbac.py` matrix + add each new module to the authorization-matrix and tenant-isolation tests (parametrize over the new viewsets)
- [ ] Extend the "no anonymous access" endpoint-enumeration test allowlist (should need no change)

## Phase 1 follow-ups (small)
- [ ] Browser/E2E pass (Playwright) + screenshots for README
- [ ] Visual QA of dark mode and mobile layouts
- [ ] Consider HttpOnly-cookie refresh token
- [ ] Profile-picture upload with validated file handling
- [ ] Per-company custom roles; ownership transfer flow
- [ ] Verify Redis-backed throttling when Redis is available
- [ ] Postgres RLS as defence-in-depth (optional)

## Later phases
3 money (sales, purchases, invoices, payments/Razorpay, finance) · 4 platform (projects, notifications/Channels/Celery, reports, subscriptions, global search, Super Admin dashboard) · 5 remaining frontend · 6 seed data, Docker, Nginx, GitHub Actions, full docs
