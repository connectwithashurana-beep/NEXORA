"""Django Admin verification workflow: Super Admin only, auditable, no auto-verification."""
import pytest
ACTION_CHECKBOX_NAME = "_selected_action"
from django.test import Client, RequestFactory
from django.urls import reverse

from django.contrib import admin as django_admin

from apps.accounts.admin import UserAdmin
from apps.accounts.models import User
from apps.accounts.rbac import Role
from apps.audit.models import AuditLog
from tests.conftest import API
from tests.factories import PASSWORD, make_company, make_user

pytestmark = pytest.mark.django_db

CHANGELIST = reverse("admin:accounts_user_changelist")
LOGIN = f"{API}/auth/login/"


@pytest.fixture
def admin_client(super_admin):
    c = Client()
    c.force_login(super_admin)
    return c


def run_action(client, name, users):
    data = {"action": name, ACTION_CHECKBOX_NAME: [str(u.pk) for u in users]}
    confirm = client.post(CHANGELIST, data)  # no `index` => Django's confirmation page
    assert confirm.status_code == 200 and "Yes, I'm sure" in confirm.content.decode()
    return client.post(CHANGELIST, {**data, "confirm": "yes"}, follow=True)


def test_super_admin_can_manage_only_the_verification_flag(admin_client):
    user = make_user(make_company(), Role.OWNER, verified=False)
    html = admin_client.get(reverse("admin:accounts_user_change", args=[user.pk])).content.decode()
    assert 'name="is_email_verified"' in html
    for untouched in ("is_active", "is_staff", "email_verified_at"):
        assert f'name="{untouched}"' not in html


def test_normal_company_users_and_hr_managers_have_no_admin_actions(tenant_a):
    admin = UserAdmin(User, django_admin.site)
    for role in (Role.OWNER, Role.ADMIN, Role.HR_MANAGER):
        request = RequestFactory().get(CHANGELIST)
        request.user = tenant_a[1][role]
        actions = admin.get_actions(request)
        assert "verify_selected_users" not in actions and "reject_selected_users" not in actions
        assert not admin.has_change_permission(request)

    hr = tenant_a[1][Role.HR_MANAGER]
    client = Client()
    client.force_login(hr)
    response = client.get(CHANGELIST)
    assert response.status_code == 302 and "/admin/login/" in response.url


def test_verify_selected_users_sets_timestamp_keeps_active_and_writes_audit(admin_client, super_admin):
    company = make_company("Approved Co")
    pending = [make_user(company, Role.OWNER, verified=False),
               make_user(company, Role.EMPLOYEE, verified=False)]
    already = make_user(company, Role.ADMIN, verified=True)
    already_stamp = already.email_verified_at
    active_before = {u.pk: u.is_active for u in pending}
    emails = {u.email for u in pending}

    response = run_action(admin_client, "verify_selected_users", pending + [already])

    for user in pending:
        user.refresh_from_db()
        assert user.is_email_verified and user.email_verified_at is not None
        assert user.is_active == active_before[user.pk]
    already.refresh_from_db()
    assert already.email_verified_at == already_stamp
    assert AuditLog.objects.filter(
        action="auth.email.verified", actor=super_admin, metadata__method="admin-action"
    ).count() == 2
    message = response.content.decode()
    assert "Verified 2 user(s)" in message and "already verified" in message


def test_reject_selected_users_deactivates_revokes_sessions_and_writes_audit(admin_client, super_admin):
    company = make_company()
    user = make_user(company, Role.OWNER, verified=False)
    token_version = user.token_version

    response = run_action(admin_client, "reject_selected_users", [user])

    user.refresh_from_db()
    assert user.is_active is False and user.is_email_verified is False
    assert user.token_version == token_version + 1
    log = AuditLog.objects.get(action="user.deactivated", actor=super_admin)
    assert log.metadata["reason"] == "rejected" and log.target_id == str(user.pk)
    assert "Rejected 1 user(s)" in response.content.decode()


def test_verified_pending_rejected_filters(admin_client, super_admin):
    company = make_company()
    verified = make_user(company, Role.OWNER, verified=True)
    pending = make_user(company, Role.EMPLOYEE, verified=False)
    rejected = make_user(company, Role.ADMIN, verified=True, is_active=False)

    expected = {
        "verified": {verified.email, rejected.email, super_admin.email},
        "pending": {pending.email},
        "rejected": {rejected.email},
    }
    for value, emails in expected.items():
        response = admin_client.get(CHANGELIST, {"verification_status": value})
        assert set(response.context["cl"].queryset.values_list("email", flat=True)) == emails


def test_manually_verified_user_can_login_only_if_company_is_active(admin_client, anon):
    company = make_company("Approved Co")
    user = make_user(company, Role.OWNER, verified=False, email="manual@approve.test")
    assert anon.post(LOGIN, {"email": user.email, "password": PASSWORD}).status_code == 403

    run_action(admin_client, "verify_selected_users", [user])
    assert anon.post(LOGIN, {"email": user.email, "password": PASSWORD}).status_code == 200

    company.suspend("not approved")
    company.save()
    assert anon.post(LOGIN, {"email": user.email, "password": PASSWORD}).status_code == 403


def test_change_page_toggle_sets_and_clears_verification_timestamp(admin_client, super_admin):
    user = make_user(make_company(), Role.OWNER, verified=False)
    url = reverse("admin:accounts_user_change", args=[user.pk])

    admin_client.post(url, {"is_email_verified": "on", "_save": "Save"}, follow=True)
    user.refresh_from_db()
    assert user.is_email_verified and user.email_verified_at is not None
    assert AuditLog.objects.filter(action="auth.email.verified", actor=super_admin,
                                   metadata__method="admin-change-page").exists()

    admin_client.post(url, {"_save": "Save"}, follow=True)
    user.refresh_from_db()
    assert not user.is_email_verified and user.email_verified_at is None
    assert AuditLog.objects.filter(action="auth.email.unverified", actor=super_admin).exists()
