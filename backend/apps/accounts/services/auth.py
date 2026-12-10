from datetime import timedelta

from django.conf import settings
from django.contrib.auth import password_validation
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from rest_framework import exceptions, serializers
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts import emails
from apps.accounts.models import User
from apps.accounts.tokens import issue_token_pair
from apps.audit.actions import Action
from apps.audit.services import log_event
from apps.common.utils import get_client_ip

_dummy_hash = None


def _burn_time(password):
    """Spend the same CPU as a real password check so unknown emails are not detectable by timing."""
    global _dummy_hash
    if _dummy_hash is None:
        _dummy_hash = make_password("nexora-timing-equaliser")
    check_password(password, _dummy_hash)


def validate_new_password(password, user=None, field=None):
    try:
        password_validation.validate_password(password, user=user)
    except DjangoValidationError as exc:
        messages = list(exc.messages)
        raise serializers.ValidationError({field: messages} if field else messages)
    return password


# --------------------------------------------------------------------- login
def login(*, request, email, password):
    """
    Authenticate and return (user, tokens).

    Brute-force protection: LOGIN_MAX_FAILED_ATTEMPTS consecutive failures lock the account for
    LOGIN_LOCKOUT_MINUTES (row-locked so concurrent guesses cannot race the counter). Every
    credential failure - unknown email, wrong password, locked - returns the *same* 401, so the
    endpoint cannot be used to discover which emails exist. A password reset clears the lock.
    """
    email = (email or "").strip().lower()
    outcome = "invalid"

    with transaction.atomic():
        user = (
            User.objects.select_for_update(of=("self",))
            .select_related("company")
            .filter(email__iexact=email)
            .first()
        )
        if user is None:
            _burn_time(password)
            log_event(action=Action.LOGIN_FAILED, request=request, metadata={"email": email, "reason": "unknown_user"})
        elif user.is_locked:
            _burn_time(password)
            log_event(action=Action.LOGIN_FAILED, actor=user, request=request, metadata={"reason": "account_locked"})
        elif not user.check_password(password):
            user.failed_login_attempts += 1
            reason = "bad_password"
            if user.failed_login_attempts >= settings.LOGIN_MAX_FAILED_ATTEMPTS:
                user.locked_until = timezone.now() + timedelta(minutes=settings.LOGIN_LOCKOUT_MINUTES)
                user.failed_login_attempts = 0
                reason = "bad_password_account_locked"
            user.save(update_fields=["failed_login_attempts", "locked_until"])
            log_event(action=Action.LOGIN_FAILED, actor=user, request=request, metadata={"reason": reason})
        elif not user.is_active:
            outcome = "disabled"
            log_event(action=Action.LOGIN_FAILED, actor=user, request=request, metadata={"reason": "account_deactivated"})
        elif user.company_id and not user.company.is_active:
            outcome = "suspended"
            log_event(action=Action.LOGIN_FAILED, actor=user, request=request, metadata={"reason": "company_suspended"})
        elif settings.EMAIL_VERIFICATION_REQUIRED and not user.is_email_verified:
            outcome = "unverified"
            log_event(action=Action.LOGIN_FAILED, actor=user, request=request, metadata={"reason": "email_not_verified"})
        else:
            user.failed_login_attempts = 0
            user.locked_until = None
            user.last_login = timezone.now()
            user.last_login_ip = get_client_ip(request)
            user.save(update_fields=["failed_login_attempts", "locked_until", "last_login", "last_login_ip"])
            log_event(action=Action.LOGIN_SUCCESS, actor=user, request=request)
            outcome = "ok"

    # Raise outside the atomic block so the failure counter/audit rows are committed.
    if outcome == "ok":
        return user, issue_token_pair(user)
    if outcome == "disabled":
        raise exceptions.PermissionDenied("This account has been deactivated.", code="account_disabled")
    if outcome == "suspended":
        raise exceptions.PermissionDenied("This company account is suspended.", code="company_suspended")
    if outcome == "unverified":
        raise exceptions.PermissionDenied(
            "Please verify your email address before signing in.", code="email_not_verified"
        )
    raise exceptions.AuthenticationFailed("Invalid email or password.", code="invalid_credentials")


def logout(*, request, user, refresh_token):
    try:
        token = RefreshToken(refresh_token)
    except TokenError:
        raise serializers.ValidationError({"refresh": ["Invalid or expired refresh token."]})
    if str(token.get("user_id")) != str(user.pk):
        # a token that belongs to someone else is treated exactly like an invalid one
        raise serializers.ValidationError({"refresh": ["Invalid or expired refresh token."]})
    try:
        token.blacklist()
    except TokenError:
        pass  # already blacklisted: logout is idempotent
    log_event(action=Action.LOGOUT, actor=user, request=request)


def logout_all(*, request, user):
    with transaction.atomic():
        user.revoke_all_sessions()
        user.save(update_fields=["token_version", "updated_at"])
        log_event(action=Action.LOGOUT_ALL, actor=user, request=request)


# ------------------------------------------------------------------ passwords
def change_password(*, request, user, old_password, new_password):
    if not user.check_password(old_password):
        raise serializers.ValidationError({"old_password": ["Current password is incorrect."]})
    validate_new_password(new_password, user, field="new_password")
    with transaction.atomic():
        user.set_password(new_password)
        user.password_changed_at = timezone.now()
        user.revoke_all_sessions()  # every other device is signed out
        user.save(update_fields=["password", "password_changed_at", "token_version", "updated_at"])
        log_event(action=Action.PASSWORD_CHANGED, actor=user, request=request)
    return issue_token_pair(user)  # keep the current device signed in


def request_password_reset(*, request, email):
    """Always succeeds from the caller's perspective (no account enumeration)."""
    user = (
        User.objects.select_related("company")
        .filter(email__iexact=(email or "").strip(), is_active=True)
        .first()
    )
    if user is None or (user.company_id and not user.company.is_active):
        return
    log_event(action=Action.PASSWORD_RESET_REQUESTED, actor=user, request=request)
    emails.send_password_reset_email(user)


def confirm_password_reset(*, request, uid, token, new_password):
    invalid = serializers.ValidationError({"token": ["This reset link is invalid or has expired."]})
    try:
        pk = force_str(urlsafe_base64_decode(uid))
        user = User.objects.filter(pk=pk, is_active=True).first()
    except (ValueError, TypeError, OverflowError, DjangoValidationError):
        user = None
    if user is None or not default_token_generator.check_token(user, token):
        raise invalid
    validate_new_password(new_password, user, field="new_password")
    with transaction.atomic():
        user.set_password(new_password)
        user.password_changed_at = timezone.now()
        user.failed_login_attempts = 0
        user.locked_until = None
        user.revoke_all_sessions()
        if not user.is_email_verified:  # receiving the link proves control of the mailbox
            user.is_email_verified = True
            user.email_verified_at = timezone.now()
        user.save(
            update_fields=[
                "password", "password_changed_at", "failed_login_attempts", "locked_until",
                "token_version", "is_email_verified", "email_verified_at", "updated_at",
            ]
        )
        log_event(action=Action.PASSWORD_RESET_COMPLETED, actor=user, request=request)
    return user


def resend_verification(*, email):
    user = User.objects.filter(email__iexact=(email or "").strip(), is_active=True).first()
    if user and not user.is_email_verified:
        emails.send_verification_email(user)
