import re
from unittest import mock

import pytest
from django.core import mail
from rest_framework.throttling import SimpleRateThrottle

from apps.accounts.models import User
from apps.accounts.rbac import Role
from apps.accounts.services.verification import make_verification_token
from apps.audit.models import AuditLog
from apps.companies.models import Company

from .conftest import API
from .factories import PASSWORD, make_company, make_user

pytestmark = pytest.mark.django_db

REGISTER = f"{API}/auth/register-company/"
VERIFY = f"{API}/auth/verify-email/"
RESEND = f"{API}/auth/resend-verification/"
LOGIN = f"{API}/auth/login/"
VALID = {"company_name": "Acme Corp", "first_name": "Asha", "last_name": "Patel",
         "email": "asha@acme.test", "password": PASSWORD}


def test_registration_creates_company_and_owner(anon):
    r = anon.post(REGISTER, VALID)
    assert r.status_code == 201
    user = User.objects.get(email="asha@acme.test")
    assert user.role == Role.OWNER
    assert user.company.name == "Acme Corp" and user.company.currency == "INR"
    assert user.is_email_verified is False and user.is_active


def test_registration_returns_no_tokens_or_secrets(anon):
    body = str(anon.post(REGISTER, VALID).data)
    assert "access" not in body and "refresh" not in body and PASSWORD not in body


def test_registration_sends_verification_email_with_link(anon):
    anon.post(REGISTER, VALID)
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == ["asha@acme.test"]
    assert re.search(r"/verify-email\?token=\S+", mail.outbox[0].body)


def test_cannot_login_before_verifying(anon):
    anon.post(REGISTER, VALID)
    r = anon.post(LOGIN, {"email": VALID["email"], "password": PASSWORD})
    assert r.status_code == 403 and r.data["code"] == "email_not_verified"


def test_registration_ignores_role_company_and_privilege_injection(anon):
    victim = make_company("Victim Co")
    payload = {**VALID, "role": "super_admin", "is_superuser": True, "is_staff": True,
               "company": str(victim.pk), "company_id": str(victim.pk)}
    assert anon.post(REGISTER, payload).status_code == 201
    user = User.objects.get(email="asha@acme.test")
    assert user.role == Role.OWNER and not user.is_superuser and not user.is_staff
    assert user.company_id != victim.pk
    assert victim.users.count() == 0


def test_duplicate_email_rejected_case_insensitively(anon):
    anon.post(REGISTER, VALID)
    r = anon.post(REGISTER, {**VALID, "email": "ASHA@Acme.test", "company_name": "Other"})
    assert r.status_code == 400 and "email" in r.data
    assert Company.objects.count() == 1


def test_duplicate_company_names_are_allowed_with_unique_slugs(anon):
    anon.post(REGISTER, VALID)
    r = anon.post(REGISTER, {**VALID, "email": "second@acme.test"})
    assert r.status_code == 201
    assert Company.objects.values("slug").distinct().count() == 2


@pytest.mark.parametrize("bad", ["short1!", "password1234", "12345678901234", "asha@acme.test"])
def test_weak_passwords_rejected(anon, bad):
    r = anon.post(REGISTER, {**VALID, "password": bad})
    assert r.status_code == 400 and "password" in r.data
    assert not User.objects.exists() and not Company.objects.exists()


@pytest.mark.parametrize("missing", ["company_name", "first_name", "email", "password"])
def test_required_fields(anon, missing):
    payload = {k: v for k, v in VALID.items() if k != missing}
    r = anon.post(REGISTER, payload)
    assert r.status_code == 400 and missing in r.data


def test_invalid_email_format_rejected(anon):
    assert anon.post(REGISTER, {**VALID, "email": "not-an-email"}).status_code == 400


def test_registration_is_atomic_company_not_left_behind_on_failure(anon):
    with mock.patch("apps.accounts.services.registration.log_event", side_effect=RuntimeError("boom")):
        r = anon.post(REGISTER, VALID)
    assert r.status_code == 500
    assert r.data["detail"] == "An unexpected error occurred."  # no internals leaked
    assert "boom" not in str(r.data)
    assert Company.objects.count() == 0 and User.objects.count() == 0


def test_registration_writes_audit_event(anon):
    anon.post(REGISTER, VALID)
    log = AuditLog.objects.get(action="company.registered")
    assert log.company.name == "Acme Corp" and log.actor_email == "asha@acme.test"


def test_registration_is_throttled(anon, monkeypatch):
    monkeypatch.setitem(SimpleRateThrottle.THROTTLE_RATES, "register", "2/hour")
    codes = [anon.post(REGISTER, {**VALID, "email": f"u{i}@acme.test"}).status_code for i in range(4)]
    assert codes[:2] == [201, 201] and 429 in codes[2:]


# ---------------------------------------------------------------- verification
def _unverified():
    return make_user(make_company(), Role.OWNER, email="new@owner.test", verified=False)


def test_valid_token_verifies_and_allows_login(anon):
    user = _unverified()
    r = anon.post(VERIFY, {"token": make_verification_token(user)})
    assert r.status_code == 200
    user.refresh_from_db()
    assert user.is_email_verified and user.email_verified_at
    assert anon.post(LOGIN, {"email": user.email, "password": PASSWORD}).status_code == 200


def test_verification_is_idempotent(anon):
    user = _unverified()
    token = make_verification_token(user)
    assert anon.post(VERIFY, {"token": token}).status_code == 200
    assert anon.post(VERIFY, {"token": token}).status_code == 200
    assert AuditLog.objects.filter(action="auth.email.verified").count() == 1


def test_tampered_token_rejected(anon):
    user = _unverified()
    token = make_verification_token(user)
    r = anon.post(VERIFY, {"token": token[:-3] + ("AAA" if not token.endswith("AAA") else "BBB")})
    assert r.status_code == 400
    user.refresh_from_db()
    assert not user.is_email_verified


def test_garbage_token_rejected(anon):
    assert anon.post(VERIFY, {"token": "garbage"}).status_code == 400
    assert anon.post(VERIFY, {}).status_code == 400


def test_expired_token_rejected(anon, settings):
    user = _unverified()
    token = make_verification_token(user)
    settings.EMAIL_VERIFICATION_MAX_AGE = -1
    r = anon.post(VERIFY, {"token": token})
    assert r.status_code == 400 and "expired" in str(r.data["token"]).lower()


def test_token_is_bound_to_current_email(anon):
    user = _unverified()
    token = make_verification_token(user)
    user.email = "changed@owner.test"
    user.save()
    assert anon.post(VERIFY, {"token": token}).status_code == 400


def test_token_cannot_verify_a_different_user(anon):
    a, b = _unverified(), make_user(make_company(), Role.OWNER, email="b@b.test", verified=False)
    anon.post(VERIFY, {"token": make_verification_token(a)})
    b.refresh_from_db()
    assert not b.is_email_verified


def test_resend_verification_sends_for_unverified_only(anon):
    user = _unverified()
    verified = make_user(make_company(), Role.OWNER, email="ok@ok.test")
    assert anon.post(RESEND, {"email": user.email}).status_code == 200
    assert len(mail.outbox) == 1
    assert anon.post(RESEND, {"email": verified.email}).status_code == 200
    assert anon.post(RESEND, {"email": "nobody@nowhere.test"}).status_code == 200
    assert len(mail.outbox) == 1


def test_resend_response_identical_for_known_and_unknown(anon):
    user = _unverified()
    assert anon.post(RESEND, {"email": user.email}).data == anon.post(RESEND, {"email": "no@no.test"}).data
