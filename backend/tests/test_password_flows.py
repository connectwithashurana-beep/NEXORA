import re

import pytest
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework.throttling import SimpleRateThrottle

from apps.accounts.models import User
from apps.accounts.rbac import Role
from apps.accounts.tokens import issue_token_pair
from apps.audit.models import AuditLog

from .conftest import API
from .factories import PASSWORD, make_company, make_user

pytestmark = pytest.mark.django_db

REQUEST = f"{API}/auth/password-reset/"
CONFIRM = f"{API}/auth/password-reset/confirm/"
LOGIN = f"{API}/auth/login/"
ME = f"{API}/auth/me/"
NEW = "Fresh-New-Pass#2026"


@pytest.fixture
def user():
    return make_user(make_company(), Role.ADMIN, email="reset@me.test")


def link_params(message):
    m = re.search(r"uid=([^&\s]+)&token=([^&\s]+)", message.body)
    return m.group(1), m.group(2)


def mint(user):
    return urlsafe_base64_encode(force_bytes(user.pk)), default_token_generator.make_token(user)


def test_request_sends_email_with_single_use_link(anon, user):
    assert anon.post(REQUEST, {"email": user.email}).status_code == 200
    assert len(mail.outbox) == 1 and mail.outbox[0].to == [user.email]
    uid, token = link_params(mail.outbox[0])
    assert uid and token


def test_request_is_identical_for_known_and_unknown_emails_and_sends_nothing_for_unknown(anon, user):
    known = anon.post(REQUEST, {"email": user.email})
    mail.outbox.clear()
    unknown = anon.post(REQUEST, {"email": "ghost@nowhere.test"})
    assert known.status_code == unknown.status_code == 200 and known.data == unknown.data
    assert mail.outbox == []


def test_no_reset_email_for_deactivated_users_or_suspended_companies(anon, user):
    User.objects.filter(pk=user.pk).update(is_active=False)
    anon.post(REQUEST, {"email": user.email})
    other = make_user(make_company(), Role.OWNER, email="susp@x.test")
    other.company.suspend("x")
    other.company.save()
    anon.post(REQUEST, {"email": other.email})
    assert mail.outbox == []


def test_confirm_sets_password_and_allows_login(anon, user):
    uid, token = mint(user)
    r = anon.post(CONFIRM, {"uid": uid, "token": token, "new_password": NEW})
    assert r.status_code == 200
    assert anon.post(LOGIN, {"email": user.email, "password": NEW}).status_code == 200
    assert anon.post(LOGIN, {"email": user.email, "password": PASSWORD}).status_code == 401
    assert AuditLog.objects.filter(action="auth.password.reset_completed", actor=user).exists()


def test_reset_link_is_single_use(anon, user):
    uid, token = mint(user)
    assert anon.post(CONFIRM, {"uid": uid, "token": token, "new_password": NEW}).status_code == 200
    again = anon.post(CONFIRM, {"uid": uid, "token": token, "new_password": "Another-Pass#999"})
    assert again.status_code == 400
    assert anon.post(LOGIN, {"email": user.email, "password": NEW}).status_code == 200  # unchanged


def test_weak_new_password_rejected_and_link_survives(anon, user):
    uid, token = mint(user)
    r = anon.post(CONFIRM, {"uid": uid, "token": token, "new_password": "password123"})
    assert r.status_code == 400 and "new_password" in r.data
    assert anon.post(CONFIRM, {"uid": uid, "token": token, "new_password": NEW}).status_code == 200


@pytest.mark.parametrize("uid,token", [("garbage", "garbage"), ("", ""), ("MQ", "abc-def")])
def test_invalid_links_give_one_generic_error(anon, uid, token):
    r = anon.post(CONFIRM, {"uid": uid, "token": token, "new_password": NEW})
    assert r.status_code == 400 and "token" in r.data


def test_token_for_one_user_cannot_reset_another(anon, user):
    victim = make_user(user.company, Role.EMPLOYEE, email="victim@me.test")
    uid_victim, _ = mint(victim)
    _, token_attacker = mint(user)
    assert anon.post(CONFIRM, {"uid": uid_victim, "token": token_attacker, "new_password": NEW}).status_code == 400
    assert anon.post(LOGIN, {"email": victim.email, "password": PASSWORD}).status_code == 200


def test_expired_link_rejected(anon, user, settings):
    uid, token = mint(user)
    settings.PASSWORD_RESET_TIMEOUT = -1
    assert anon.post(CONFIRM, {"uid": uid, "token": token, "new_password": NEW}).status_code == 400


def test_deactivated_user_cannot_use_a_previously_issued_link(anon, user):
    uid, token = mint(user)
    User.objects.filter(pk=user.pk).update(is_active=False)
    assert anon.post(CONFIRM, {"uid": uid, "token": token, "new_password": NEW}).status_code == 400


def test_reset_signs_out_all_existing_sessions(anon, user):
    old = issue_token_pair(user)
    uid, token = mint(user)
    anon.post(CONFIRM, {"uid": uid, "token": token, "new_password": NEW})
    anon.credentials(HTTP_AUTHORIZATION=f"Bearer {old['access']}")
    assert anon.get(ME).status_code == 401


def test_reset_clears_account_lock(anon, user):
    for _ in range(5):
        anon.post(LOGIN, {"email": user.email, "password": "Wrong-Password-1!"})
    assert User.objects.get(pk=user.pk).is_locked
    uid, token = mint(User.objects.get(pk=user.pk))
    anon.post(CONFIRM, {"uid": uid, "token": token, "new_password": NEW})
    assert anon.post(LOGIN, {"email": user.email, "password": NEW}).status_code == 200


def test_reset_marks_unverified_invited_user_as_verified(anon):
    invited = make_user(make_company(), Role.EMPLOYEE, email="inv@x.test", verified=False, password=None)
    uid, token = mint(invited)
    assert anon.post(CONFIRM, {"uid": uid, "token": token, "new_password": NEW}).status_code == 200
    invited.refresh_from_db()
    assert invited.is_email_verified
    assert anon.post(LOGIN, {"email": invited.email, "password": NEW}).status_code == 200


def test_reset_request_is_throttled(anon, user, monkeypatch):
    monkeypatch.setitem(SimpleRateThrottle.THROTTLE_RATES, "password_reset", "2/hour")
    codes = [anon.post(REQUEST, {"email": user.email}).status_code for _ in range(4)]
    assert codes == [200, 200, 429, 429]


def test_reset_confirm_is_throttled(anon, monkeypatch):
    monkeypatch.setitem(SimpleRateThrottle.THROTTLE_RATES, "token_confirm", "2/hour")
    codes = [anon.post(CONFIRM, {"uid": "x", "token": "y", "new_password": NEW}).status_code for _ in range(4)]
    assert codes[:2] == [400, 400] and codes[2:] == [429, 429]
