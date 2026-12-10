import pytest
from django.db import IntegrityError, transaction

from apps.accounts.models import User
from apps.accounts.rbac import (
    ROLE_PERMISSIONS, ROLE_RANK, Perm, Role, assignable_roles, role_has_permission,
)

from .factories import PASSWORD, make_company, make_super_admin, make_user

pytestmark = pytest.mark.django_db


# ------------------------------------------------------------------ RBAC matrix
def test_all_nine_roles_exist_and_are_ranked_and_mapped():
    assert {r.value for r in Role} == {
        "super_admin", "owner", "admin", "hr_manager", "finance_manager",
        "sales_manager", "inventory_manager", "project_manager", "employee",
    }
    for role in Role:
        assert role in ROLE_RANK and role in ROLE_PERMISSIONS


def test_super_admin_holds_no_tenant_permissions():
    assert ROLE_PERMISSIONS[Role.SUPER_ADMIN] == frozenset()


def test_employee_cannot_manage_users_or_view_audit():
    perms = ROLE_PERMISSIONS[Role.EMPLOYEE]
    assert not any(p.startswith("users.") for p in perms) and Perm.AUDIT_VIEW not in perms


@pytest.mark.parametrize("role", [Role.FINANCE_MANAGER, Role.SALES_MANAGER, Role.INVENTORY_MANAGER, Role.PROJECT_MANAGER])
def test_functional_managers_have_no_user_admin_rights(role):
    assert not role_has_permission(role, Perm.USERS_CREATE)
    assert not role_has_permission(role, Perm.USERS_VIEW)
    assert not role_has_permission(role, Perm.COMPANY_UPDATE)


def test_hr_manager_can_view_users_only():
    assert role_has_permission(Role.HR_MANAGER, Perm.USERS_VIEW)
    for p in (Perm.USERS_CREATE, Perm.USERS_UPDATE, Perm.USERS_CHANGE_ROLE, Perm.USERS_DEACTIVATE, Perm.COMPANY_UPDATE):
        assert not role_has_permission(Role.HR_MANAGER, p)


def test_only_owner_and_admin_have_every_permission():
    full = {r for r, p in ROLE_PERMISSIONS.items() if p == Perm.ALL}
    assert full == {Role.OWNER, Role.ADMIN}


def test_rank_hierarchy_is_strict():
    assert ROLE_RANK[Role.SUPER_ADMIN] > ROLE_RANK[Role.OWNER] > ROLE_RANK[Role.ADMIN] > ROLE_RANK[Role.HR_MANAGER] > ROLE_RANK[Role.EMPLOYEE]


def test_assignable_roles_never_include_equal_higher_or_super_admin():
    for role in Role:
        for target in assignable_roles(role):
            assert ROLE_RANK[target] < ROLE_RANK[role]
            assert target != Role.SUPER_ADMIN and target != Role.OWNER


def test_owner_can_assign_admin_but_admin_cannot():
    assert Role.ADMIN in assignable_roles(Role.OWNER)
    assert Role.ADMIN not in assignable_roles(Role.ADMIN)
    assert Role.OWNER not in assignable_roles(Role.OWNER)


@pytest.mark.parametrize("role", [r for r in Role if r not in (Role.OWNER, Role.ADMIN)])
def test_roles_without_change_role_permission_assign_nothing(role):
    assert assignable_roles(role) == []


# ------------------------------------------------------------- DB invariants
def test_non_super_admin_requires_company():
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.create(email="x@x.test", first_name="x", role=Role.EMPLOYEE, company=None)


def test_super_admin_cannot_have_company():
    company = make_company()
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.create(email="x@x.test", first_name="x", role=Role.SUPER_ADMIN, company=company)


def test_tenant_user_cannot_be_staff_or_superuser_at_db_level():
    company = make_company()
    for flag in ("is_staff", "is_superuser"):
        with pytest.raises(IntegrityError), transaction.atomic():
            User.objects.create(email=f"{flag}@x.test", first_name="x", role=Role.ADMIN, company=company, **{flag: True})


def test_only_one_owner_per_company():
    company = make_company()
    make_user(company, Role.OWNER)
    with pytest.raises(IntegrityError), transaction.atomic():
        make_user(company, Role.OWNER)


def test_each_company_can_have_its_own_owner():
    make_user(make_company(), Role.OWNER)
    make_user(make_company(), Role.OWNER)


def test_email_unique_case_insensitively_even_via_raw_orm():
    company = make_company()
    make_user(company, email="Person@Example.test")
    with pytest.raises(IntegrityError), transaction.atomic():
        make_user(company, email="person@EXAMPLE.test")


def test_email_is_normalised_to_lowercase():
    assert make_user(make_company(), email="MiXeD@Example.TEST").email == "mixed@example.test"


def test_create_user_refuses_super_admin_role_and_missing_company():
    with pytest.raises(ValueError):
        User.objects.create_user("a@a.test", PASSWORD, role=Role.SUPER_ADMIN, company=make_company())
    with pytest.raises(ValueError):
        User.objects.create_user("b@b.test", PASSWORD, role=Role.EMPLOYEE)


def test_create_superuser_is_platform_scoped():
    su = make_super_admin()
    assert su.role == Role.SUPER_ADMIN and su.company_id is None
    assert su.is_staff and su.is_superuser and su.is_email_verified


def test_passwords_are_hashed_never_stored_plain():
    user = make_user(make_company())
    assert user.password != PASSWORD and "$" in user.password


def test_company_slug_is_unique_for_duplicate_names():
    a, b = make_company("Same Name"), make_company("Same Name")
    assert a.slug != b.slug


def test_company_defaults_to_inr():
    assert make_company().currency == "INR"


def test_tenant_queryset_for_company_fails_closed():
    from apps.audit.models import AuditLog
    assert AuditLog.objects.none().count() == 0
    # TenantQuerySet semantics are exercised through the scoped viewsets; here: None => empty
    from apps.common.models import TenantQuerySet
    qs = TenantQuerySet(model=User)
    assert qs.for_company(None).count() == 0
