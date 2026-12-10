from datetime import timedelta

import jwt
import pytest
from django.utils import timezone
from rest_framework.throttling import SimpleRateThrottle
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from apps.accounts.models import User
from apps.accounts.rbac import Role
from apps.accounts.tokens import issue_token_pair
from apps.audit.models import AuditLog

from .conftest import API, client_for
from .factories import PASSWORD, make_company, make_user

pytestmark = pytest.mark.django_db

LOGIN = f"{API}/auth/login/"
REFRESH = f"{API}/auth/token/refresh/"
LOGOUT = f"{API}/auth/logout/"
LOGOUT_ALL = f"{API}/auth/logout-all/"
ME = f"{API}/auth/me/"
CHANGE_PW = f"{API}/auth/change-password/"


@pytest.fixture
def user():
    return make_user(make_company("Login Co"), Role.OWNER, email="owner@login.test")


def login(client, email="owner@login.test", password=PASSWORD):
    return client.post(LOGIN, {"email": email, "password": password})


# --------------------------------------------------------------------- login
def test_login_success_returns_tokens_and_user(anon, user):
    r = login(anon)
    assert r.status_code == 200
    assert r.data["access"] and r.data["refresh"]
    assert r.data["user"]["role"] == "owner"
    assert r.data["user"]["company"]["name"] == "Login Co"
    assert "users.create" in r.data["user"]["permissions"]
    assert "password" not in r.data["user"]


def test_login_updates_last_login_and_audits(anon, user):
    login(anon)
    user.refresh_from_db()
    assert user.last_login and user.last_login_ip
    assert AuditLog.objects.filter(action="auth.login.success", actor=user).exists()


def test_login_is_case_insensitive_on_email(anon, user):
    assert login(anon, email="OWNER@Login.TEST").status_code == 200


def test_wrong_password_and_unknown_email_are_indistinguishable(anon, user):
    wrong = login(anon, password="Wrong-Password-1!")
    unknown = login(anon, email="ghost@nowhere.test")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.data == unknown.data


def test_unverified_user_blocked_only_after_correct_password(anon):
    make_user(make_company(), Role.OWNER, email="unv@x.test", verified=False)
    assert login(anon, "unv@x.test").status_code == 403
    assert login(anon, "unv@x.test", "Wrong-Password-1!").status_code == 401  # no hint without the password


def test_verification_requirement_can_be_disabled(anon, settings):
    settings.EMAIL_VERIFICATION_REQUIRED = False
    make_user(make_company(), Role.OWNER, email="unv@x.test", verified=False)
    assert login(anon, "unv@x.test").status_code == 200


def test_deactivated_user_cannot_login(anon, user):
    user.is_active = False
    user.save()
    r = login(anon)
    assert r.status_code == 403 and r.data["code"] == "account_disabled"


def test_suspended_company_users_cannot_login(anon, user):
    user.company.suspend("non-payment")
    user.company.save()
    r = login(anon)
    assert r.status_code == 403 and r.data["code"] == "company_suspended"


def test_account_locks_after_repeated_failures_even_for_correct_password(anon, user):
    for _ in range(5):
        assert login(anon, password="Wrong-Password-1!").status_code == 401
    user.refresh_from_db()
    assert user.is_locked
    locked = login(anon)  # correct password, but locked
    assert locked.status_code == 401 and locked.data["detail"] == "Invalid email or password."
    assert AuditLog.objects.filter(action="auth.login.failed", metadata__reason="account_locked").exists()


def test_lock_expires(anon, user):
    for _ in range(5):
        login(anon, password="Wrong-Password-1!")
    User.objects.filter(pk=user.pk).update(locked_until=timezone.now() - timedelta(seconds=1))
    assert login(anon).status_code == 200


def test_successful_login_resets_failure_counter(anon, user):
    for _ in range(2):
        for _ in range(4):
            login(anon, password="Wrong-Password-1!")
        assert login(anon).status_code == 200


def test_lockout_is_per_account(anon, user):
    other = make_user(user.company, Role.EMPLOYEE, email="other@login.test")
    for _ in range(5):
        login(anon, password="Wrong-Password-1!")
    assert login(anon, other.email).status_code == 200


def test_login_throttled_per_ip(anon, monkeypatch):
    monkeypatch.setitem(SimpleRateThrottle.THROTTLE_RATES, "login", "3/min")
    codes = [login(anon, "ghost@nowhere.test").status_code for _ in range(5)]
    assert codes[:3] == [401, 401, 401] and codes[3:] == [429, 429]


def test_failed_login_audit_never_contains_the_password(anon, user):
    login(anon, password="Wrong-Password-1!")
    login(anon, email="ghost@nowhere.test", password="Another-Secret-9!")
    dump = str(list(AuditLog.objects.values_list("metadata", flat=True)))
    assert "Wrong-Password-1!" not in dump and "Another-Secret-9!" not in dump


# ------------------------------------------------------------- JWT behaviour
def test_protected_endpoint_requires_token(anon):
    assert anon.get(ME).status_code == 401


def test_garbage_and_malformed_authorization_headers(anon):
    for header in ("Bearer garbage", "Bearer ", "Token abc", "Basic YTpi", "Bearer a.b.c"):
        anon.credentials(HTTP_AUTHORIZATION=header)
        assert anon.get(ME).status_code == 401


def test_refresh_token_cannot_be_used_as_access_token(anon, user):
    anon.credentials(HTTP_AUTHORIZATION=f"Bearer {issue_token_pair(user)['refresh']}")
    assert anon.get(ME).status_code == 401


def test_access_token_cannot_be_used_to_refresh(anon, user):
    assert anon.post(REFRESH, {"refresh": issue_token_pair(user)["access"]}).status_code == 401


def test_refresh_rotates_and_old_refresh_is_blacklisted(anon, user):
    pair = issue_token_pair(user)
    r = anon.post(REFRESH, {"refresh": pair["refresh"]})
    assert r.status_code == 200 and r.data["refresh"] != pair["refresh"]
    assert anon.post(REFRESH, {"refresh": pair["refresh"]}).status_code == 401  # replay of rotated token
    anon.credentials(HTTP_AUTHORIZATION=f"Bearer {r.data['access']}")
    assert anon.get(ME).status_code == 200


def test_tampered_signature_rejected(anon, user):
    token = issue_token_pair(user)["access"]
    head, payload, sig = token.split(".")
    anon.credentials(HTTP_AUTHORIZATION=f"Bearer {head}.{payload}.{sig[:-2]}xx")
    assert anon.get(ME).status_code == 401


def test_token_signed_with_foreign_key_rejected(anon, user):
    forged = jwt.encode(
        {"token_type": "access", "user_id": str(user.pk), "tv": 0, "jti": "x" * 32,
         "exp": int((timezone.now() + timedelta(hours=1)).timestamp())},
        "attacker-key-attacker-key-attacker-key", algorithm="HS256",
    )
    anon.credentials(HTTP_AUTHORIZATION=f"Bearer {forged}")
    assert anon.get(ME).status_code == 401


def test_alg_none_token_rejected(anon, user):
    forged = jwt.encode({"token_type": "access", "user_id": str(user.pk), "tv": 0, "jti": "y" * 32,
                         "exp": int((timezone.now() + timedelta(hours=1)).timestamp())}, key=None, algorithm="none")
    anon.credentials(HTTP_AUTHORIZATION=f"Bearer {forged}")
    assert anon.get(ME).status_code == 401


def test_expired_access_token_rejected(anon, user):
    refresh = RefreshToken.for_user(user)
    refresh["tv"] = user.token_version
    access = refresh.access_token
    access.set_exp(lifetime=-timedelta(seconds=5))
    anon.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    assert anon.get(ME).status_code == 401


def test_token_without_version_claim_rejected(anon, user):
    anon.credentials(HTTP_AUTHORIZATION=f"Bearer {AccessToken.for_user(user)}")
    assert anon.get(ME).status_code == 401


def test_token_for_unknown_user_rejected(anon, user):
    token = AccessToken.for_user(user)
    token["user_id"] = "00000000-0000-0000-0000-000000000000"
    token["tv"] = 0
    anon.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    assert anon.get(ME).status_code == 401


def test_deactivated_user_token_dies_immediately(user):
    client = client_for(user)
    assert client.get(ME).status_code == 200
    User.objects.filter(pk=user.pk).update(is_active=False)
    assert client.get(ME).status_code == 401


def test_refresh_denied_for_deactivated_user(anon, user):
    pair = issue_token_pair(user)
    User.objects.filter(pk=user.pk).update(is_active=False)
    assert anon.post(REFRESH, {"refresh": pair["refresh"]}).status_code == 401


def test_suspended_company_blocks_existing_tokens_and_refresh(anon, user):
    pair = issue_token_pair(user)
    user.company.suspend("test")
    user.company.save()
    anon.credentials(HTTP_AUTHORIZATION=f"Bearer {pair['access']}")
    r = anon.get(ME)
    assert r.status_code == 403 and r.data["code"] == "company_suspended"
    anon.credentials()
    assert anon.post(REFRESH, {"refresh": pair["refresh"]}).status_code == 403


def test_role_is_read_from_database_not_from_token(user):
    client = client_for(user)
    assert client.get(f"{API}/users/").status_code == 200
    User.objects.filter(pk=user.pk).update(role=Role.EMPLOYEE)  # demoted after token was minted
    assert client.get(f"{API}/users/").status_code == 403


# ----------------------------------------------------------- logout / sessions
def test_logout_blacklists_refresh_token(anon, user):
    pair = login(anon).data
    client = client_for(user)
    assert client.post(LOGOUT, {"refresh": pair["refresh"]}).status_code == 200
    assert anon.post(REFRESH, {"refresh": pair["refresh"]}).status_code == 401
    assert AuditLog.objects.filter(action="auth.logout", actor=user).exists()


def test_logout_requires_authentication(anon, user):
    assert anon.post(LOGOUT, {"refresh": issue_token_pair(user)["refresh"]}).status_code == 401


def test_logout_cannot_revoke_another_users_refresh_token(user):
    other = make_user(user.company, Role.EMPLOYEE)
    victim_refresh = issue_token_pair(other)["refresh"]
    r = client_for(user).post(LOGOUT, {"refresh": victim_refresh})
    assert r.status_code == 400
    assert APIClientRefresh(victim_refresh) == 200  # victim's token is still alive


def APIClientRefresh(refresh):
    from rest_framework.test import APIClient
    return APIClient().post(REFRESH, {"refresh": refresh}).status_code


def test_logout_with_invalid_token_is_a_clean_400(user):
    assert client_for(user).post(LOGOUT, {"refresh": "junk"}).status_code == 400


def test_logout_all_invalidates_every_session(anon, user):
    first, second = issue_token_pair(user), issue_token_pair(user)
    client = client_for(user)
    assert client.post(LOGOUT_ALL).status_code == 200
    anon.credentials(HTTP_AUTHORIZATION=f"Bearer {first['access']}")
    assert anon.get(ME).status_code == 401
    anon.credentials()
    assert anon.post(REFRESH, {"refresh": second["refresh"]}).status_code == 401
    assert login(anon).status_code == 200  # a fresh login still works


# ------------------------------------------------------------ change password
def test_change_password_wrong_old_password(user):
    r = client_for(user).post(CHANGE_PW, {"old_password": "nope", "new_password": "Brand-New-Pass#77"})
    assert r.status_code == 400 and "old_password" in r.data


def test_change_password_rejects_weak_new_password(user):
    r = client_for(user).post(CHANGE_PW, {"old_password": PASSWORD, "new_password": "password123"})
    assert r.status_code == 400 and "new_password" in r.data


def test_change_password_revokes_old_tokens_but_returns_fresh_ones(anon, user):
    old = issue_token_pair(user)
    r = client_for(user).post(CHANGE_PW, {"old_password": PASSWORD, "new_password": "Brand-New-Pass#77"})
    assert r.status_code == 200
    anon.credentials(HTTP_AUTHORIZATION=f"Bearer {old['access']}")
    assert anon.get(ME).status_code == 401
    anon.credentials(HTTP_AUTHORIZATION=f"Bearer {r.data['access']}")
    assert anon.get(ME).status_code == 200
    anon.credentials()
    assert login(anon, password=PASSWORD).status_code == 401
    assert login(anon, password="Brand-New-Pass#77").status_code == 200
    assert AuditLog.objects.filter(action="auth.password.changed", actor=user).exists()


# ------------------------------------------------------------------ profile
def test_me_returns_role_permissions_company(user):
    data = client_for(user).get(ME).data
    assert data["email"] == user.email and data["role"] == "owner" and data["company"]["slug"]
    assert data["permissions"] == sorted(data["permissions"]) and len(data["permissions"]) == 8


def test_me_patch_updates_profile_only(user):
    other_company = make_company("Other")
    r = client_for(user).patch(ME, {"first_name": "Zed", "phone": "+91 98765 43210", "role": "super_admin",
                                    "email": "hijack@x.test", "company": str(other_company.pk), "is_superuser": True})
    assert r.status_code == 200 and r.data["first_name"] == "Zed"
    user.refresh_from_db()
    assert user.role == Role.OWNER and user.email == "owner@login.test"
    assert user.company_id != other_company.pk and not user.is_superuser


def test_me_patch_rejects_bad_phone(user):
    assert client_for(user).patch(ME, {"phone": "abc"}).status_code == 400
