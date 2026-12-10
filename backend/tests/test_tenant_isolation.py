"""
Cross-tenant attack tests. The attacker is always the MOST privileged tenant role (Company
Owner of company A) - if even they cannot reach company B, no weaker role can either.
"""
import types
import uuid

import pytest
from django.contrib.auth.models import AnonymousUser

from apps.accounts.models import User
from apps.accounts.rbac import TENANT_ROLES, Role
from apps.accounts.views import UserViewSet
from apps.audit.models import AuditLog
from apps.companies.models import Company

from .conftest import API, client_for

pytestmark = pytest.mark.django_db

USERS = f"{API}/users/"
AUDIT = f"{API}/audit-logs/"
COMPANY = f"{API}/company/"


@pytest.fixture
def attacker(tenant_a):
    return client_for(tenant_a[1][Role.OWNER])


def snapshot(user):
    user.refresh_from_db()
    return (user.first_name, user.last_name, user.role, user.is_active, user.token_version, user.phone)


# ------------------------------------------------------- ID manipulation (IDOR)
@pytest.mark.parametrize("victim_role", TENANT_ROLES)
@pytest.mark.parametrize("method,suffix,body", [
    ("get", "", None),
    ("patch", "", {"first_name": "Pwned", "phone": "+91 99999 99999"}),
    ("post", "change-role/", {"role": "employee"}),
    ("post", "deactivate/", None),
    ("post", "activate/", None),
    ("post", "resend-invitation/", None),
])
def test_owner_of_A_cannot_touch_any_user_of_B_by_swapping_the_id(tenant_a, tenant_b, attacker, victim_role, method, suffix, body):
    victim = tenant_b[1][victim_role]
    before = snapshot(victim)
    r = getattr(attacker, method)(f"{USERS}{victim.pk}/{suffix}", body)
    assert r.status_code == 404, f"{method.upper()} {suffix or 'detail'} leaked: {r.status_code}"
    assert snapshot(victim) == before


def test_404_does_not_reveal_whether_the_foreign_id_exists(tenant_b, attacker):
    real_foreign = attacker.get(f"{USERS}{tenant_b[1][Role.EMPLOYEE].pk}/")
    nonexistent = attacker.get(f"{USERS}{uuid.uuid4()}/")
    assert real_foreign.status_code == nonexistent.status_code == 404
    assert real_foreign.data == nonexistent.data


def test_every_role_gets_404_for_foreign_user_ids(tenant_a, tenant_b):
    victim = tenant_b[1][Role.EMPLOYEE]
    for role in (Role.OWNER, Role.ADMIN, Role.HR_MANAGER):  # roles allowed to read users at all
        assert client_for(tenant_a[1][role]).get(f"{USERS}{victim.pk}/").status_code == 404
    for role in (Role.FINANCE_MANAGER, Role.EMPLOYEE):  # roles without users.view: denied outright
        assert client_for(tenant_a[1][role]).get(f"{USERS}{victim.pk}/").status_code == 403


def test_attacker_cannot_use_own_company_actions_on_foreign_resources(tenant_a, tenant_b, attacker):
    foreign_log = AuditLog.objects.filter(company=tenant_b[0]).first() or AuditLog.objects.create(company=tenant_b[0], action="x.y")
    assert attacker.get(f"{AUDIT}{foreign_log.pk}/").status_code == 404


# ----------------------------------------------------- list / search / filters
def test_list_contains_only_own_company(tenant_a, tenant_b, attacker):
    r = attacker.get(USERS, {"page_size": 100})
    assert {x["id"] for x in r.data["results"]} == {str(u.pk) for u in tenant_a[1].values()}


def test_searching_for_a_foreign_email_finds_nothing(tenant_b, attacker):
    r = attacker.get(USERS, {"search": tenant_b[1][Role.OWNER].email})
    assert r.status_code == 200 and r.data["count"] == 0


@pytest.mark.parametrize("params", [
    lambda a, b: {"company": str(b[0].pk)},
    lambda a, b: {"company_id": str(b[0].pk)},
    lambda a, b: {"company__id": str(b[0].pk)},
    lambda a, b: {"company__name": b[0].name},
    lambda a, b: {"tenant": str(b[0].pk)},
    lambda a, b: {"ordering": "company"},
    lambda a, b: {"ordering": "-company__name"},
])
def test_company_selecting_query_parameters_are_ignored(tenant_a, tenant_b, attacker, params):
    r = attacker.get(USERS, {**params(tenant_a, tenant_b), "page_size": 100})
    assert r.status_code == 200 and r.data["count"] == 8
    assert {x["id"] for x in r.data["results"]} == {str(u.pk) for u in tenant_a[1].values()}


@pytest.mark.parametrize("header", ["HTTP_X_COMPANY_ID", "HTTP_X_TENANT_ID", "HTTP_X_TENANT", "HTTP_COMPANY_ID", "HTTP_X_ORIGINAL_COMPANY"])
def test_tenant_headers_are_ignored(tenant_a, tenant_b, attacker, header):
    r = attacker.get(USERS, {"page_size": 100}, **{header: str(tenant_b[0].pk)})
    assert r.data["count"] == 8
    assert not {x["id"] for x in r.data["results"]} & {str(u.pk) for u in tenant_b[1].values()}


@pytest.mark.parametrize("probe", ["' OR 1=1 --", "1; DROP TABLE accounts_user;--", "\" OR \"\"=\"", "%' UNION SELECT * FROM accounts_user--"])
def test_sql_injection_probes_cannot_widen_scope_or_crash(tenant_a, tenant_b, attacker, probe):
    for params in ({"search": probe}, {"role": probe}, {"ordering": probe}, {"is_active": probe}):
        r = attacker.get(USERS, params)
        assert r.status_code < 500
        if r.status_code == 200:
            assert r.data["count"] <= 8
            assert not {x["id"] for x in r.data["results"]} & {str(u.pk) for u in tenant_b[1].values()}
    assert User.objects.count() == 16  # nothing dropped


# ----------------------------------------------------------------- audit logs
def test_audit_logs_never_cross_tenants(tenant_a, tenant_b, attacker):
    client_for(tenant_b[1][Role.OWNER]).post(USERS, {"email": "secret@b.test", "first_name": "S", "role": "employee"})
    attacker.patch(f"{API}/auth/me/", {"first_name": "Mine"})  # give A at least one event of its own
    r = attacker.get(AUDIT, {"page_size": 100})
    assert r.status_code == 200
    assert r.data["count"] > 0
    assert {str(x["company"]) for x in r.data["results"]} == {str(tenant_a[0].pk)}  # never None, never B
    assert "secret@b.test" not in str(r.data)
    assert not AuditLog.objects.filter(company=tenant_b[0]).filter(pk__in=[x["id"] for x in r.data["results"]]).exists()


def test_platform_level_audit_rows_without_a_company_are_hidden_from_tenants(anon, tenant_a, attacker):
    anon.post(f"{API}/auth/login/", {"email": "ghost@nowhere.test", "password": "Whatever-123!"})
    assert AuditLog.objects.filter(company__isnull=True, action="auth.login.failed").exists()
    assert "ghost@nowhere.test" not in str(attacker.get(AUDIT, {"page_size": 100}).data)


def test_audit_filter_by_foreign_actor_or_target_returns_nothing(tenant_b, attacker):
    victim = tenant_b[1][Role.OWNER]
    client_for(victim).patch(f"{API}/auth/me/", {"first_name": "Changed"})
    assert attacker.get(AUDIT, {"actor": str(victim.pk)}).data["count"] == 0
    assert attacker.get(AUDIT, {"target_id": str(victim.pk)}).data["count"] == 0


# -------------------------------------------------------------------- company
def test_company_endpoint_always_returns_the_callers_company(tenant_a, tenant_b, attacker):
    for params in ({}, {"company": str(tenant_b[0].pk)}, {"id": str(tenant_b[0].pk)}):
        r = attacker.get(COMPANY, params, HTTP_X_COMPANY_ID=str(tenant_b[0].pk))
        assert r.status_code == 200 and r.data["id"] == str(tenant_a[0].pk)


def test_company_patch_cannot_target_or_alter_another_company(tenant_a, tenant_b, attacker):
    before = Company.objects.get(pk=tenant_b[0].pk).name
    r = attacker.patch(f"{COMPANY}?company={tenant_b[0].pk}", {"id": str(tenant_b[0].pk), "name": "Hijacked A"}, HTTP_X_COMPANY_ID=str(tenant_b[0].pk))
    assert r.status_code == 200 and r.data["id"] == str(tenant_a[0].pk)
    assert Company.objects.get(pk=tenant_b[0].pk).name == before
    assert Company.objects.get(pk=tenant_a[0].pk).name == "Hijacked A"


def test_no_company_detail_route_exists_to_enumerate_tenants(tenant_b, attacker):
    assert attacker.get(f"{COMPANY}{tenant_b[0].pk}/").status_code == 404


# ------------------------------------------------------ super admin separation
@pytest.mark.parametrize("method,path,body", [
    ("get", USERS, None), ("post", USERS, {"email": "a@a.test", "first_name": "a", "role": "employee"}),
    ("get", AUDIT, None), ("get", COMPANY, None), ("patch", COMPANY, {"name": "x"}),
    ("get", f"{USERS}assignable-roles/", None),
])
def test_super_admin_has_no_implicit_access_to_tenant_endpoints(super_admin, method, path, body):
    assert getattr(client_for(super_admin), method)(path, body).status_code == 403


def test_super_admin_cannot_reach_a_specific_tenant_user_through_tenant_routes(super_admin, tenant_a):
    victim = tenant_a[1][Role.EMPLOYEE]
    c = client_for(super_admin)
    assert c.get(f"{USERS}{victim.pk}/").status_code == 403
    assert c.post(f"{USERS}{victim.pk}/deactivate/").status_code == 403
    assert c.post(f"{USERS}{victim.pk}/change-role/", {"role": "admin"}).status_code == 403


# ----------------------------------------------------- mixin fails closed (unit)
def _scoped_view(user):
    view = UserViewSet()
    view.request = types.SimpleNamespace(user=user)
    view.action = "list"
    return view


def test_scoped_queryset_is_empty_for_a_user_without_company(super_admin, tenant_a):
    assert User.objects.count() > 0
    assert _scoped_view(super_admin).get_queryset().count() == 0


def test_scoped_queryset_is_empty_for_anonymous(tenant_a):
    assert _scoped_view(AnonymousUser()).get_queryset().count() == 0


def test_scoped_queryset_only_contains_own_company(tenant_a, tenant_b):
    qs = _scoped_view(tenant_a[1][Role.OWNER]).get_queryset()
    assert qs.count() == 8 and set(qs.values_list("company_id", flat=True)) == {tenant_a[0].pk}


def test_another_tenant_being_suspended_does_not_affect_me(tenant_a, tenant_b, attacker):
    tenant_b[0].suspend("x")
    tenant_b[0].save()
    assert attacker.get(USERS).status_code == 200
    assert client_for(tenant_b[1][Role.OWNER]).get(USERS).status_code == 403
