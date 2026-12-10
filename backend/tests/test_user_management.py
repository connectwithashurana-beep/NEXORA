import re

import pytest
from django.core import mail

from apps.accounts.models import User
from apps.accounts.rbac import Role
from apps.accounts.tokens import issue_token_pair
from apps.audit.models import AuditLog

from .conftest import API, client_for

pytestmark = pytest.mark.django_db

USERS = f"{API}/users/"


def detail(u):
    return f"{USERS}{u.pk}/"


def new_user_payload(**kw):
    return {"email": "new.hire@co.test", "first_name": "New", "last_name": "Hire", "role": "employee", **kw}


# ------------------------------------------------------------------- creation
def test_owner_invites_user_into_own_company(tenant_a):
    company, u = tenant_a
    r = client_for(u[Role.OWNER]).post(USERS, new_user_payload(role="hr_manager"))
    assert r.status_code == 201
    created = User.objects.get(email="new.hire@co.test")
    assert created.company_id == company.pk and created.role == Role.HR_MANAGER
    assert not created.has_usable_password() and created.created_by_id == u[Role.OWNER].pk
    assert r.data["invitation_pending"] is True and "password" not in r.data
    assert len(mail.outbox) == 1 and re.search(r"reset-password\?uid=\S+&token=\S+&invite=1", mail.outbox[0].body)


def test_invited_user_can_set_password_and_login(tenant_a, anon):
    _, u = tenant_a
    client_for(u[Role.ADMIN]).post(USERS, new_user_payload())
    m = re.search(r"uid=([^&\s]+)&token=([^&\s]+)", mail.outbox[0].body)
    assert anon.post(f"{API}/auth/password-reset/confirm/", {"uid": m[1], "token": m[2], "new_password": "Welcome-Aboard#55"}).status_code == 200
    assert anon.post(f"{API}/auth/login/", {"email": "new.hire@co.test", "password": "Welcome-Aboard#55"}).status_code == 200


@pytest.mark.parametrize("actor,allowed", [
    (Role.OWNER, ["admin", "hr_manager", "finance_manager", "sales_manager", "inventory_manager", "project_manager", "employee"]),
    (Role.ADMIN, ["hr_manager", "finance_manager", "sales_manager", "inventory_manager", "project_manager", "employee"]),
])
def test_assignable_roles_endpoint_matches_hierarchy(tenant_a, actor, allowed):
    _, u = tenant_a
    r = client_for(u[actor]).get(f"{USERS}assignable-roles/")
    assert r.status_code == 200 and [x["value"] for x in r.data] == allowed


@pytest.mark.parametrize("role", ["owner", "super_admin", "SUPER_ADMIN", "root", "", "Owner"])
def test_owner_cannot_grant_owner_or_super_admin_or_junk_roles(tenant_a, role):
    _, u = tenant_a
    r = client_for(u[Role.OWNER]).post(USERS, new_user_payload(role=role))
    assert r.status_code == 400 and not User.objects.filter(email="new.hire@co.test").exists()


@pytest.mark.parametrize("role", ["owner", "admin", "super_admin"])
def test_admin_cannot_create_admin_owner_or_super_admin(tenant_a, role):
    _, u = tenant_a
    assert client_for(u[Role.ADMIN]).post(USERS, new_user_payload(role=role)).status_code == 400


@pytest.mark.parametrize("role", [Role.HR_MANAGER, Role.FINANCE_MANAGER, Role.SALES_MANAGER,
                                  Role.INVENTORY_MANAGER, Role.PROJECT_MANAGER, Role.EMPLOYEE])
def test_non_admin_roles_cannot_create_users(tenant_a, role):
    _, u = tenant_a
    assert client_for(u[role]).post(USERS, new_user_payload()).status_code == 403
    assert not User.objects.filter(email="new.hire@co.test").exists()


def test_duplicate_email_rejected_across_the_whole_platform(tenant_a, tenant_b):
    _, a = tenant_a
    _, b = tenant_b
    r = client_for(a[Role.OWNER]).post(USERS, new_user_payload(email=b[Role.EMPLOYEE].email.upper()))
    assert r.status_code == 400


def test_payload_cannot_inject_company_or_privilege_flags(tenant_a, tenant_b):
    company_a, a = tenant_a
    company_b, _ = tenant_b
    r = client_for(a[Role.OWNER]).post(USERS, new_user_payload(
        company=str(company_b.pk), company_id=str(company_b.pk), is_superuser=True, is_staff=True, is_active=False))
    assert r.status_code == 201
    created = User.objects.get(email="new.hire@co.test")
    assert created.company_id == company_a.pk and not created.is_superuser and not created.is_staff and created.is_active


# --------------------------------------------------------------- list / search
def test_list_is_paginated_and_company_scoped(tenant_a, tenant_b):
    company_a, a = tenant_a
    _, b = tenant_b
    r = client_for(a[Role.OWNER]).get(USERS)
    assert r.status_code == 200 and r.data["count"] == 8
    ids = {x["id"] for x in r.data["results"]}
    assert ids == {str(u.pk) for u in a.values()}
    assert not ids & {str(u.pk) for u in b.values()}


@pytest.mark.parametrize("role,expected", [(Role.OWNER, 200), (Role.ADMIN, 200), (Role.HR_MANAGER, 200),
                                           (Role.FINANCE_MANAGER, 403), (Role.SALES_MANAGER, 403),
                                           (Role.INVENTORY_MANAGER, 403), (Role.PROJECT_MANAGER, 403), (Role.EMPLOYEE, 403)])
def test_who_may_list_users(tenant_a, role, expected):
    _, u = tenant_a
    assert client_for(u[role]).get(USERS).status_code == expected


def test_filter_search_order_and_page_size(tenant_a):
    _, u = tenant_a
    c = client_for(u[Role.OWNER])
    assert c.get(USERS, {"role": "employee"}).data["count"] == 1
    assert c.get(USERS, {"search": u[Role.SALES_MANAGER].email}).data["count"] == 1
    assert len(c.get(USERS, {"page_size": 3}).data["results"]) == 3
    assert c.get(USERS, {"page_size": 3, "page": 3}).status_code == 200
    emails = [x["email"] for x in c.get(USERS, {"ordering": "email", "page_size": 100}).data["results"]]
    assert emails == sorted(emails)
    assert len(c.get(USERS, {"page_size": 100000}).data["results"]) <= 100


def test_hr_manager_has_read_only_access(tenant_a):
    _, u = tenant_a
    hr = client_for(u[Role.HR_MANAGER])
    target = u[Role.EMPLOYEE]
    assert hr.get(detail(target)).status_code == 200
    assert hr.patch(detail(target), {"first_name": "X"}).status_code == 403
    assert hr.post(f"{detail(target)}change-role/", {"role": "admin"}).status_code == 403
    assert hr.post(f"{detail(target)}deactivate/").status_code == 403


# ------------------------------------------------------------------ role change
def test_owner_changes_role_and_audit_records_before_after(tenant_a):
    _, u = tenant_a
    r = client_for(u[Role.OWNER]).post(f"{detail(u[Role.EMPLOYEE])}change-role/", {"role": "sales_manager"})
    assert r.status_code == 200 and r.data["role"] == "sales_manager"
    log = AuditLog.objects.get(action="user.role_changed")
    assert log.metadata == {"from": "employee", "to": "sales_manager"} and log.actor == u[Role.OWNER]


def test_role_change_takes_effect_on_the_targets_very_next_request(tenant_a):
    _, u = tenant_a
    target_client = client_for(u[Role.EMPLOYEE])
    assert target_client.get(USERS).status_code == 403
    client_for(u[Role.OWNER]).post(f"{detail(u[Role.EMPLOYEE])}change-role/", {"role": "hr_manager"})
    assert target_client.get(USERS).status_code == 200  # same access token, new role


@pytest.mark.parametrize("target_role", [Role.ADMIN, Role.OWNER])
def test_admin_cannot_modify_equal_or_higher_roles(tenant_a, target_role):
    _, u = tenant_a
    admin = client_for(u[Role.ADMIN])
    t = u[target_role]
    assert admin.post(f"{detail(t)}change-role/", {"role": "employee"}).status_code == 403
    assert admin.post(f"{detail(t)}deactivate/").status_code == 403
    assert admin.patch(detail(t), {"first_name": "Pwned"}).status_code == 403
    t.refresh_from_db()
    assert t.is_active and t.first_name != "Pwned"


def test_nobody_can_change_the_owners_role(tenant_a):
    _, u = tenant_a
    for actor in (Role.OWNER, Role.ADMIN):
        assert client_for(u[actor]).post(f"{detail(u[Role.OWNER])}change-role/", {"role": "employee"}).status_code == 403
    assert User.objects.get(pk=u[Role.OWNER].pk).role == Role.OWNER


@pytest.mark.parametrize("role", ["owner", "super_admin", "nonsense", ""])
def test_cannot_escalate_via_role_change(tenant_a, role):
    _, u = tenant_a
    for actor in (Role.OWNER, Role.ADMIN):
        r = client_for(u[actor]).post(f"{detail(u[Role.EMPLOYEE])}change-role/", {"role": role})
        assert r.status_code in (400, 403)
    assert User.objects.get(pk=u[Role.EMPLOYEE].pk).role == Role.EMPLOYEE


def test_admin_cannot_promote_someone_to_admin(tenant_a):
    _, u = tenant_a
    assert client_for(u[Role.ADMIN]).post(f"{detail(u[Role.EMPLOYEE])}change-role/", {"role": "admin"}).status_code == 403


@pytest.mark.parametrize("actor", [Role.OWNER, Role.ADMIN])
def test_users_cannot_change_their_own_role_or_deactivate_themselves(tenant_a, actor):
    _, u = tenant_a
    c, me = client_for(u[actor]), u[actor]
    assert c.post(f"{detail(me)}change-role/", {"role": "employee"}).status_code == 403
    assert c.post(f"{detail(me)}deactivate/").status_code == 403
    assert c.patch(detail(me), {"first_name": "Self"}).status_code == 403
    me.refresh_from_db()
    assert me.is_active and me.role == actor


def test_employee_cannot_escalate_themselves(tenant_a):
    _, u = tenant_a
    c, me = client_for(u[Role.EMPLOYEE]), u[Role.EMPLOYEE]
    assert c.post(f"{detail(me)}change-role/", {"role": "admin"}).status_code == 403
    assert c.patch(detail(me), {"role": "admin"}).status_code == 403
    assert c.patch(f"{API}/auth/me/", {"role": "admin"}).status_code == 200  # profile endpoint ignores role
    assert User.objects.get(pk=me.pk).role == Role.EMPLOYEE


def test_patch_ignores_role_email_company_and_flags(tenant_a, tenant_b):
    company_b, _ = tenant_b
    _, u = tenant_a
    t = u[Role.EMPLOYEE]
    r = client_for(u[Role.OWNER]).patch(detail(t), {
        "first_name": "Renamed", "role": "admin", "email": "x@x.test", "company": str(company_b.pk),
        "is_superuser": True, "is_active": False})
    assert r.status_code == 200
    t.refresh_from_db()
    assert t.first_name == "Renamed" and t.role == Role.EMPLOYEE and t.email != "x@x.test"
    assert t.is_active and not t.is_superuser


# ------------------------------------------------------ deactivation / activation
def test_deactivation_kills_live_sessions_and_blocks_login(tenant_a, anon):
    _, u = tenant_a
    target = u[Role.EMPLOYEE]
    live = client_for(target)
    pair = issue_token_pair(target)
    assert live.get(f"{API}/auth/me/").status_code == 200
    assert client_for(u[Role.OWNER]).post(f"{detail(target)}deactivate/").status_code == 200
    assert live.get(f"{API}/auth/me/").status_code == 401
    assert anon.post(f"{API}/auth/token/refresh/", {"refresh": pair["refresh"]}).status_code == 401
    assert anon.post(f"{API}/auth/login/", {"email": target.email, "password": "Sup3r-Secret-Pass!42"}).status_code == 403
    assert AuditLog.objects.filter(action="user.deactivated", target_id=str(target.pk)).exists()


def test_reactivation_restores_access(tenant_a, anon):
    _, u = tenant_a
    target = u[Role.EMPLOYEE]
    owner = client_for(u[Role.OWNER])
    owner.post(f"{detail(target)}deactivate/")
    assert owner.post(f"{detail(target)}activate/").status_code == 200
    assert anon.post(f"{API}/auth/login/", {"email": target.email, "password": "Sup3r-Secret-Pass!42"}).status_code == 200


def test_no_hard_delete_and_no_put(tenant_a):
    _, u = tenant_a
    c = client_for(u[Role.OWNER])
    # Unmapped methods are denied by the fail-closed permission check (403) before routing (405).
    assert c.delete(detail(u[Role.EMPLOYEE])).status_code in (403, 405)
    assert c.put(detail(u[Role.EMPLOYEE]), {"first_name": "x"}).status_code in (403, 405)
    assert User.objects.get(pk=u[Role.EMPLOYEE].pk).first_name != "x"


def test_resend_invitation_only_for_pending_users(tenant_a):
    _, u = tenant_a
    c = client_for(u[Role.OWNER])
    c.post(USERS, new_user_payload())
    pending = User.objects.get(email="new.hire@co.test")
    mail.outbox.clear()
    assert c.post(f"{detail(pending)}resend-invitation/").status_code == 200 and len(mail.outbox) == 1
    assert c.post(f"{detail(u[Role.EMPLOYEE])}resend-invitation/").status_code == 400


def test_unknown_and_malformed_ids_are_404(tenant_a):
    _, u = tenant_a
    c = client_for(u[Role.OWNER])
    for bad in ("00000000-0000-0000-0000-000000000000", "1", "abc", "../../etc/passwd", "' OR 1=1 --"):
        assert c.get(f"{USERS}{bad}/").status_code == 404


# ---------------------------------------------------------------------- summary
def test_summary_counts_are_real_and_company_scoped(tenant_a, tenant_b):
    _, a = tenant_a
    c = client_for(a[Role.OWNER])
    c.post(USERS, new_user_payload())  # pending invitation
    User.objects.filter(pk=a[Role.EMPLOYEE].pk).update(is_active=False)
    d = c.get(f"{USERS}summary/").data
    assert d["total"] == 9 and d["active"] == 8 and d["inactive"] == 1 and d["invitations_pending"] == 1
    assert d["by_role"]["owner"] == 1 and d["by_role"]["employee"] == 2 and sum(d["by_role"].values()) == 9


def test_summary_requires_users_view_permission(tenant_a):
    _, a = tenant_a
    assert client_for(a[Role.HR_MANAGER]).get(f"{USERS}summary/").status_code == 200
    assert client_for(a[Role.EMPLOYEE]).get(f"{USERS}summary/").status_code == 403
