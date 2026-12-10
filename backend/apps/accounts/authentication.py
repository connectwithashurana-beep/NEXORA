from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import exceptions
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken
from rest_framework_simplejwt.settings import api_settings


def load_user_for_token(token):
    """
    Resolve the user for a validated token, re-checking *current* server-side state.
    Used by both request authentication and token refresh.
    """
    User = get_user_model()
    try:
        user_id = token[api_settings.USER_ID_CLAIM]
    except KeyError:
        raise InvalidToken("Token contained no recognizable user identification.")
    try:
        user = User.objects.select_related("company").get(**{api_settings.USER_ID_FIELD: user_id})
    except (User.DoesNotExist, ValueError, DjangoValidationError):
        raise exceptions.AuthenticationFailed("User not found.", code="user_not_found")

    if not user.is_active:
        raise exceptions.AuthenticationFailed("This account is deactivated.", code="user_inactive")
    if token.get("tv") != user.token_version:
        raise exceptions.AuthenticationFailed(
            "Your session is no longer valid. Please sign in again.", code="token_revoked"
        )
    if user.company_id and not user.company.is_active:
        raise exceptions.PermissionDenied("This company account is suspended.", code="company_suspended")
    return user


class NexoraJWTAuthentication(JWTAuthentication):
    def get_user(self, validated_token):
        return load_user_for_token(validated_token)
