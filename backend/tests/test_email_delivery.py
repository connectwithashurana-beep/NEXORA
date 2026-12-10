"""Email delivery must never be reported as successful when SMTP actually failed."""
from io import StringIO
from unittest import mock

import pytest
from django.conf import settings
from django.core.management import call_command

from apps.accounts.rbac import Role
from tests.conftest import API
from tests.factories import PASSWORD, make_company, make_user

pytestmark = pytest.mark.django_db

REGISTER = f"{API}/auth/register-company/"
RESEND = f"{API}/auth/resend-verification/"
LOGIN = f"{API}/auth/login/"
VALID = {
    "company_name": "Acme Corp", "first_name": "Asha", "last_name": "Patel",
    "email": "asha@acme.test", "password": PASSWORD,
}


def test_registration_reports_smtp_failure(anon):
    with mock.patch("apps.accounts.emails.send_mail", side_effect=RuntimeError("smtp down")):
        r = anon.post(REGISTER, VALID)
    assert r.status_code == 503
    assert "delivery failed" in str(r.data["detail"]).lower()


def test_resend_reports_smtp_failure(anon):
    user = make_user(make_company(), Role.OWNER, email="new@owner.test", verified=False)
    with mock.patch("apps.accounts.emails.send_mail", side_effect=RuntimeError("smtp down")):
        r = anon.post(RESEND, {"email": user.email})
    assert r.status_code == 503
    assert "delivery failed" in str(r.data["detail"]).lower()


def test_email_test_command_checks_smtp_delivery_and_token(anon, settings):
    user = make_user(make_company(), Role.OWNER, email="new@owner.test", verified=False)
    settings.EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    out = StringIO()
    connection = mock.MagicMock()
    with mock.patch(
        "apps.accounts.management.commands.send_test_email.get_connection", return_value=connection
    ), mock.patch("apps.accounts.management.commands.send_test_email.send_mail", return_value=1) as send:
        call_command("send_test_email", "--to", "tester@example.test", "--email", user.email, stdout=out)
    text = out.getvalue()
    assert "SMTP connection: OK" in text
    assert "delivered to tester@example.test" in text
    assert f"{settings.FRONTEND_URL}/verify-email?token=" in text
    assert "Token valid" in text
    assert send.call_args.kwargs["fail_silently"] is False
