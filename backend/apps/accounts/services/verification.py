from django.conf import settings
from django.core import signing
from django.utils import timezone
from rest_framework import serializers

from apps.audit.actions import Action
from apps.audit.services import log_event

SALT = "nexora.accounts.email-verification"


def make_verification_token(user):
    """Signed, expiring token bound to the user's *current* email (changing it voids the link)."""
    return signing.dumps({"uid": str(user.pk), "email": user.email}, salt=SALT)


def verify_email_token(token, request=None):
    from apps.accounts.models import User

    try:
        data = signing.loads(token, salt=SALT, max_age=settings.EMAIL_VERIFICATION_MAX_AGE)
    except signing.SignatureExpired:
        raise serializers.ValidationError({"token": ["This verification link has expired."]}, code="token_expired")
    except signing.BadSignature:
        raise serializers.ValidationError({"token": ["This verification link is invalid."]}, code="token_invalid")

    user = User.objects.filter(pk=data.get("uid"), email=data.get("email")).first()
    if user is None:
        raise serializers.ValidationError({"token": ["This verification link is invalid."]}, code="token_invalid")
    if not user.is_email_verified:
        user.is_email_verified = True
        user.email_verified_at = timezone.now()
        user.save(update_fields=["is_email_verified", "email_verified_at", "updated_at"])
        log_event(action=Action.EMAIL_VERIFIED, actor=user, target=user, request=request)
    return user
