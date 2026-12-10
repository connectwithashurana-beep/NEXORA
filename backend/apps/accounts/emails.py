import logging

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from .services.verification import make_verification_token

logger = logging.getLogger("nexora.email")


class EmailDeliveryError(Exception):
    """Raised when an email could not be delivered (SMTP error, timeout, etc.)."""


def _is_console():
    return "console" in settings.EMAIL_BACKEND or not settings.EMAIL_HOST


def _send(subject, body, to, *, strict=False, link=None):
    """Send one email. `fail_silently=False` is mandatory: real failures must be visible."""
    if link and _is_console():  # no SMTP configured: surface the link in Deploy Logs
        logger.warning("EMAIL LINK for %s (%s): %s", to, subject, link)
    try:
        send_mail(f"[NEXORA] {subject}", body, settings.DEFAULT_FROM_EMAIL, [to], fail_silently=False)
        return True
    except Exception as exc:
        # Log the complete error for operators (never log credentials). The client only
        # gets the exception class - no SMTP conversation, mailbox or credential details.
        logger.exception("Failed to send email '%s' to %s", subject, to)
        if strict and not _is_console():
            raise EmailDeliveryError(
                f"Email delivery failed ({type(exc).__name__}). "
                "Check the backend email configuration and server logs."
            ) from exc
        return False


def _reset_link(user, invite=False):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    suffix = "&invite=1" if invite else ""
    return f"{settings.FRONTEND_URL}/reset-password?uid={uid}&token={token}{suffix}"


def send_verification_email(user):
    link = f"{settings.FRONTEND_URL}/verify-email?token={make_verification_token(user)}"
    hours = settings.EMAIL_VERIFICATION_MAX_AGE // 3600
    return _send(
        "Verify your email address",
        f"Hi {user.first_name},\n\nWelcome to NEXORA. Confirm your email address to activate "
        f"your account:\n\n{link}\n\nThis link expires in {hours} hours. If you did not create "
        "an account, you can ignore this email.\n",
        user.email,
        link=link,
        strict=True,  # never claim the verification email was sent when delivery failed
    )


def send_password_reset_email(user):
    hours = max(settings.PASSWORD_RESET_TIMEOUT // 3600, 1)
    return _send(
        "Reset your password",
        f"Hi {user.first_name},\n\nUse the link below to choose a new password:\n\n"
        f"{_reset_link(user)}\n\nThe link can be used once and expires in {hours} hours. If you "
        "did not request this, you can ignore this email - your password has not changed.\n",
        user.email,
        link=_reset_link(user),
    )


def send_invitation_email(user, invited_by):
    hours = max(settings.PASSWORD_RESET_TIMEOUT // 3600, 1)
    company = user.company.name if user.company_id else "NEXORA"
    return _send(
        f"You have been invited to {company}",
        f"Hi {user.first_name},\n\n{invited_by.full_name or invited_by.email} invited you to join "
        f"{company} on NEXORA as {user.get_role_display()}.\n\nSet your password to get started:"
        f"\n\n{_reset_link(user, invite=True)}\n\nThis invitation expires in {hours} hours.\n",
        user.email,
    )
