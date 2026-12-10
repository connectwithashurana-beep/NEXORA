import pytest

from apps.accounts.rbac import Role
from apps.audit.models import AuditLog
from apps.audit.services import log_event, sanitize

from .conftest import API, client_for
from .factories import PASSWORD

pytestmark = pytest.mark.django_db

AUDIT = f"{API}/audit-logs/"


@pytest.fixture
def entry(tenant_a):
    return log_event(action="test.event", actor=tenant_a[1][Role.OWNER], company=tenant_a[0], metadata={"k": "v"})


# ----------------------------------------------------------------- immutability
def test_cannot_modify_an_existing_entry(entry):
    entry.action = "tampered"
    with pytest.raises(PermissionError):
        entry.save()


def test_cannot_delete_entries(entry):
    with pytest.raises(PermissionError):
        entry.delete()
    with pytest.raises(PermissionError):
        AuditLog.objects.all().delete()
    assert AuditLog.objects.filter(pk=entry.pk).exists()


def test_cannot_bulk_update_entries(entry):
    with pytest.raises(PermissionError):
        AuditLog.objects.all().update(action="x")
    with pytest.raises(PermissionError):
        AuditLog.objects.bulk_update([entry], ["action"])
    entry.refresh_from_db()
    assert entry.action == "test.event"


# ------------------------------------------------------------------ sanitising
def test_sanitize_strips_credentials_recursively():
    clean = sanitize({"ok": 1, "password": "x", "new_password": "x", "refresh_token": "t", "Authorization": "Bearer z",
                      "nested": {"api_secret": "s", "keep": "me"}, "items": [{"token": "t", "n": 2}]})
    assert clean == {"ok": 1, "nested": {"keep": "me"}, "items": [{"n": 2}]}


def test_log_event_never_persists_secrets(tenant_a):
    row = log_event(action="x.y", actor=tenant_a[1][Role.OWNER], metadata={"password": PASSWORD, "info": "fine"})
    assert PASSWORD not in str(row.metadata) and row.metadata == {"info": "fine"}


# ------------------------------------------------------------- client IP capture
def test_ip_is_taken_from_remote_addr_and_spoofed_forwarded_for_is_ignored(anon):
    anon.post(f"{API}/auth/login/", {"email": "a@a.test", "password": "x"}, HTTP_X_FORWARDED_FOR="6.6.6.6", REMOTE_ADDR="10.1.2.3")
    assert AuditLog.objects.latest("created_at").ip_address == "10.1.2.3"


def test_forwarded_for_is_trusted_only_for_configured_proxies_and_only_the_proxy_appended_entry(anon, settings):
    settings.TRUSTED_PROXY_COUNT = 1
    anon.post(f"{API}/auth/login/", {"email": "a@a.test", "password": "x"},
              HTTP_X_FORWARDED_FOR="6.6.6.6, 203.0.113.9", REMOTE_ADDR="10.0.0.1")
    assert AuditLog.objects.latest("created_at").ip_address == "203.0.113.9"  # attacker-supplied 6.6.6.6 ignored


def test_garbage_forwarded_for_does_not_crash(anon, settings):
    settings.TRUSTED_PROXY_COUNT = 1
    r = anon.post(f"{API}/auth/login/", {"email": "a@a.test", "password": "x"}, HTTP_X_FORWARDED_FOR="not-an-ip")
    assert r.status_code == 401 and AuditLog.objects.latest("created_at").ip_address is None


# --------------------------------------------------------------- what is logged
def test_company_update_logs_field_level_diff(tenant_a):
    client_for(tenant_a[1][Role.OWNER]).patch(f"{API}/company/", {"name": "Renamed", "currency": "usd"})
    log = AuditLog.objects.get(action="company.updated")
    assert log.metadata["changes"] == {"name": ["Alpha Industries", "Renamed"], "currency": ["INR", "USD"]}


def test_noop_update_writes_no_audit_row(tenant_a):
    client_for(tenant_a[1][Role.OWNER]).patch(f"{API}/company/", {"name": "Alpha Industries"})
    assert not AuditLog.objects.filter(action="company.updated").exists()


def test_user_create_and_deactivate_are_logged_with_actor_and_target(tenant_a):
    owner = tenant_a[1][Role.OWNER]
    c = client_for(owner)
    target_id = c.post(f"{API}/users/", {"email": "n@n.test", "first_name": "N", "role": "employee"}).data["id"]
    c.post(f"{API}/users/{target_id}/deactivate/")
    for action in ("user.created", "user.deactivated"):
        row = AuditLog.objects.get(action=action)
        assert row.actor == owner and row.target_id == target_id and row.company == tenant_a[0]


def test_failed_logins_are_recorded_without_a_company_when_email_is_unknown(anon):
    anon.post(f"{API}/auth/login/", {"email": "ghost@nowhere.test", "password": "Nope-12345!"})
    row = AuditLog.objects.get(action="auth.login.failed")
    assert row.company is None and row.actor is None and row.metadata["reason"] == "unknown_user"


def test_audit_row_written_atomically_with_the_change(tenant_a):
    """If the change rolls back, so does its audit row (and vice versa)."""
    from unittest import mock
    owner = tenant_a[1][Role.OWNER]
    target = tenant_a[1][Role.EMPLOYEE]
    with mock.patch("apps.accounts.services.users.log_event", side_effect=RuntimeError):
        r = client_for(owner).post(f"{API}/users/{target.pk}/change-role/", {"role": "hr_manager"})
    assert r.status_code == 500
    target.refresh_from_db()
    assert target.role == Role.EMPLOYEE  # role change rolled back with the failed audit write


# ------------------------------------------------------------------ API access
@pytest.mark.parametrize("role,expected", [(Role.OWNER, 200), (Role.ADMIN, 200), (Role.HR_MANAGER, 403),
                                           (Role.FINANCE_MANAGER, 403), (Role.EMPLOYEE, 403)])
def test_only_owner_and_admin_read_the_audit_trail(tenant_a, role, expected):
    assert client_for(tenant_a[1][role]).get(AUDIT).status_code == expected


def test_audit_api_is_read_only(tenant_a, entry):
    c = client_for(tenant_a[1][Role.OWNER])
    for method in ("post", "put", "patch", "delete"):
        assert getattr(c, method)(f"{AUDIT}{entry.pk}/", {"action": "x"}).status_code in (403, 405)
    assert c.post(AUDIT, {"action": "forged"}).status_code in (403, 405)
    assert not AuditLog.objects.filter(action="forged").exists()


def test_filters(tenant_a):
    c = client_for(tenant_a[1][Role.OWNER])
    c.patch(f"{API}/auth/me/", {"first_name": "Z"})
    c.patch(f"{API}/company/", {"name": "New Name"})
    assert c.get(AUDIT, {"action": "company.updated"}).data["count"] == 1
    assert c.get(AUDIT, {"action_prefix": "profile."}).data["count"] == 1
    assert c.get(AUDIT, {"created_after": "2999-01-01T00:00:00Z"}).data["count"] == 0
