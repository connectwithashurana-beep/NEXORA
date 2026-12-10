import pytest
from django.core.management import call_command
from django.db import IntegrityError, transaction

from apps.accounts.models import User
from apps.accounts.rbac import TENANT_ROLES, Role
from apps.audit.models import AuditLog
from apps.companies.models import Company

from .conftest import API, client_for
from .factories import PASSWORD, make_super_admin

pytestmark = pytest.mark.django_db

COMPANIES = f"{API}/platform/companies/"
OVERVIEW = f"{API}/platform/overview/"
PLATFORM_AUDIT = f"{API}/platform/audit-logs/"
ME = f"{API}/auth/me/"


@pytest.fixture
def root(super_admin):
    return client_for(super_admin)


def test_super_admin_lists_all_companies_with_real_user_counts(root, tenant_a, tenant_b):
    r = root.get(COMPANIES)
    assert r.status_code == 200 and r.data["count"] == 2
    assert {c["user_count"] for c in r.data["results"]} == {8}


def test_filter_and_search_companies(root, tenant_a, tenant_b):
    tenant_b[0].suspend("x")
    tenant_b[0].save()
    assert root.get(COMPANIES, {"status": "suspended"}).data["count"] == 1
    assert root.get(COMPANIES, {"search": "Alpha"}).data["count"] == 1


def test_overview_reports_real_aggregates(root, tenant_a, tenant_b):
    tenant_b[0].suspend("x")
    tenant_b[0].save()
    User.objects.filter(pk=tenant_a[1][Role.EMPLOYEE].pk).update(is_active=False)
    d = root.get(OVERVIEW).data
    assert d == {"companies_total": 2, "companies_active": 1, "companies_suspended": 1,
                 "companies_new_30d": 2, "users_total": 16, "users_active": 15}


def test_super_admin_me_has_no_company_and_no_tenant_permissions(root):
    d = root.get(ME).data
    assert d["role"] == "super_admin" and d["company"] is None and d["permissions"] == []


def test_suspend_requires_a_reason(root, tenant_a):
    assert root.post(f"{COMPANIES}{tenant_a[0].pk}/suspend/", {}).status_code == 400
    assert Company.objects.get(pk=tenant_a[0].pk).is_active


def test_suspension_locks_out_the_whole_company_immediately_and_only_that_company(root, tenant_a, tenant_b, anon):
    live = client_for(tenant_a[1][Role.OWNER])
    other = client_for(tenant_b[1][Role.OWNER])
    assert live.get(f"{API}/users/").status_code == 200
    r = root.post(f"{COMPANIES}{tenant_a[0].pk}/suspend/", {"reason": "Payment overdue"})
    assert r.status_code == 200 and r.data["status"] == "suspended"
    assert live.get(f"{API}/users/").status_code == 403
    assert client_for(tenant_a[1][Role.EMPLOYEE]).get(ME).status_code == 403
    assert anon.post(f"{API}/auth/login/", {"email": tenant_a[1][Role.OWNER].email, "password": PASSWORD}).status_code == 403
    assert other.get(f"{API}/users/").status_code == 200
    log = AuditLog.objects.get(action="company.suspended")
    assert log.company == tenant_a[0] and log.actor.is_super_admin and log.metadata["reason"] == "Payment overdue"


def test_reactivation_restores_access(root, tenant_a):
    root.post(f"{COMPANIES}{tenant_a[0].pk}/suspend/", {"reason": "x"})
    assert root.post(f"{COMPANIES}{tenant_a[0].pk}/activate/").status_code == 200
    assert client_for(tenant_a[1][Role.OWNER]).get(f"{API}/users/").status_code == 200
    assert AuditLog.objects.filter(action="company.activated").exists()


def test_platform_audit_spans_companies_and_filters(root, tenant_a, tenant_b):
    client_for(tenant_a[1][Role.OWNER]).patch(f"{ME}", {"first_name": "A"})
    client_for(tenant_b[1][Role.OWNER]).patch(f"{ME}", {"first_name": "B"})
    d = root.get(PLATFORM_AUDIT, {"page_size": 100}).data
    assert {str(x["company"]) for x in d["results"]} >= {str(tenant_a[0].pk), str(tenant_b[0].pk)}
    only_a = root.get(PLATFORM_AUDIT, {"company": str(tenant_a[0].pk)}).data
    assert only_a["count"] and {str(x["company"]) for x in only_a["results"]} == {str(tenant_a[0].pk)}


# ------------------------------------------------ nobody else can use /platform/
PLATFORM_ROUTES = [("get", COMPANIES), ("get", OVERVIEW), ("get", PLATFORM_AUDIT)]


@pytest.mark.parametrize("role", TENANT_ROLES)
@pytest.mark.parametrize("method,path", PLATFORM_ROUTES)
def test_no_tenant_role_can_use_platform_endpoints(tenant_a, role, method, path):
    assert getattr(client_for(tenant_a[1][role]), method)(path).status_code == 403


@pytest.mark.parametrize("role", TENANT_ROLES)
def test_no_tenant_role_can_suspend_companies(tenant_a, tenant_b, role):
    r = client_for(tenant_a[1][role]).post(f"{COMPANIES}{tenant_b[0].pk}/suspend/", {"reason": "sabotage"})
    assert r.status_code == 403 and Company.objects.get(pk=tenant_b[0].pk).is_active


def test_anonymous_cannot_use_platform_endpoints(anon):
    for _, path in PLATFORM_ROUTES:
        assert anon.get(path).status_code == 401


def test_platform_api_is_read_and_suspend_only(root, tenant_a):
    for method in ("post", "put", "patch", "delete"):
        assert getattr(root, method)(f"{COMPANIES}{tenant_a[0].pk}/", {"name": "x"}).status_code in (403, 405)
    assert root.post(COMPANIES, {"name": "x"}).status_code in (403, 405)
    assert Company.objects.filter(pk=tenant_a[0].pk).exists()


# ------------------------------------- super admin is explicitly, narrowly granted
def test_super_admin_role_alone_is_not_enough_staff_flags_are_required(tenant_a):
    su = make_super_admin()
    User.objects.filter(pk=su.pk).update(is_superuser=False, is_staff=False)
    assert client_for(User.objects.get(pk=su.pk)).get(OVERVIEW).status_code == 403


def test_a_tenant_user_cannot_be_promoted_to_super_admin_even_directly_in_the_database(tenant_a):
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.filter(pk=tenant_a[1][Role.OWNER].pk).update(role=Role.SUPER_ADMIN)


def test_super_admin_cannot_be_created_through_any_api_path(anon, tenant_a):
    r = anon.post(f"{API}/auth/register-company/", {"company_name": "Evil", "first_name": "E", "email": "evil@x.test",
                                                     "password": PASSWORD, "role": "super_admin", "is_superuser": True})
    assert r.status_code == 201 and User.objects.get(email="evil@x.test").role == Role.OWNER
    for actor in (Role.OWNER, Role.ADMIN):
        c = client_for(tenant_a[1][actor])
        assert c.post(f"{API}/users/", {"email": "su@x.test", "first_name": "x", "role": "super_admin"}).status_code == 400
        assert c.post(f"{API}/users/{tenant_a[1][Role.EMPLOYEE].pk}/change-role/", {"role": "super_admin"}).status_code in (400, 403)
    assert User.objects.filter(role=Role.SUPER_ADMIN).count() == 0


def test_createsuperuser_command_is_the_only_provisioning_path(monkeypatch):
    monkeypatch.setenv("DJANGO_SUPERUSER_PASSWORD", "Ops-Console-Pass#2026")
    call_command("createsuperuser", interactive=False, email="ops@nexora.test", first_name="Ops")
    su = User.objects.get(email="ops@nexora.test")
    assert su.role == Role.SUPER_ADMIN and su.company_id is None and su.is_superuser and su.is_staff and su.is_email_verified


def test_super_admin_login_and_company_not_required(anon):
    su = make_super_admin(email="boss@nexora.test")
    r = anon.post(f"{API}/auth/login/", {"email": su.email, "password": PASSWORD})
    assert r.status_code == 200 and r.data["user"]["role"] == "super_admin" and r.data["user"]["company"] is None
