from django.db.models import Count
from django_filters import rest_framework as df
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenRefreshView

from apps.common.tenancy import TenantScopedMixin
from apps.common.throttling import (
    LoginRateThrottle, PasswordResetRateThrottle, RegisterRateThrottle,
    ResendVerificationRateThrottle, TokenConfirmRateThrottle,
)

from . import serializers as s
from .emails import EmailDeliveryError
from .models import User
from .permissions import HasPermission, IsSameTenantObject, IsTenantUser
from .rbac import Perm, Role, assignable_roles
from .services import auth as auth_service
from .services import registration, users as user_service
from .services.verification import verify_email_token


# =============================================================== authentication
class PublicAPIView(APIView):
    """
    Unauthenticated endpoint. Declaring a WWW-Authenticate header makes DRF answer a failed
    credential check with 401 (without it DRF downgrades AuthenticationFailed to 403).
    """

    permission_classes = [AllowAny]
    authentication_classes = []

    def get_authenticate_header(self, request):
        return 'Bearer realm="api"'


class RegisterCompanyView(PublicAPIView):
    throttle_classes = [RegisterRateThrottle]

    @extend_schema(
        tags=["Auth"], summary="Register a company and its owner",
        request=s.CompanyRegistrationSerializer,
        responses={201: s.DetailSerializer, 503: s.DetailSerializer},
        description=(
            "Creates a new company (tenant) and its **Company Owner** account in one transaction. "
            "The role is always `owner`; it cannot be supplied. A verification email is sent; "
            "if delivery fails the API reports the error (HTTP 503) instead of claiming success."
        ),
    )
    def post(self, request):
        ser = s.CompanyRegistrationSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            registration.register_company(request=request, **ser.validated_data)
        except EmailDeliveryError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        return Response(
            {"detail": "Company registered. Check your email to verify your address, then sign in."},
            status=status.HTTP_201_CREATED,
        )


class LoginView(PublicAPIView):
    throttle_classes = [LoginRateThrottle]

    @extend_schema(
        tags=["Auth"], summary="Sign in", request=s.LoginSerializer,
        responses={
            200: s.LoginResponseSerializer,
            401: OpenApiResponse(description="Invalid credentials (identical for unknown email / wrong password / locked)."),
            403: OpenApiResponse(description="`email_not_verified`, `account_disabled` or `company_suspended`."),
            429: OpenApiResponse(description="Throttled."),
        },
    )
    def post(self, request):
        ser = s.LoginSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user, tokens = auth_service.login(request=request, **ser.validated_data)
        return Response({**tokens, "user": s.MeSerializer(user).data})


class RefreshView(TokenRefreshView):
    serializer_class = s.NexoraTokenRefreshSerializer
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(tags=["Auth"], summary="Rotate tokens", request=s.RefreshInputSerializer,
                   responses={200: s.TokenPairSerializer})
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class LogoutView(APIView):
    @extend_schema(tags=["Auth"], summary="Sign out (blacklists the refresh token)",
                   request=s.RefreshInputSerializer, responses={200: s.DetailSerializer})
    def post(self, request):
        ser = s.RefreshInputSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        auth_service.logout(request=request, user=request.user, refresh_token=ser.validated_data["refresh"])
        return Response({"detail": "Signed out."})


class LogoutAllView(APIView):
    @extend_schema(tags=["Auth"], summary="Sign out of every device", request=None,
                   responses={200: s.DetailSerializer})
    def post(self, request):
        auth_service.logout_all(request=request, user=request.user)
        return Response({"detail": "All sessions have been signed out."})


class VerifyEmailView(PublicAPIView):
    throttle_classes = [TokenConfirmRateThrottle]

    @extend_schema(tags=["Auth"], summary="Confirm email address", request=s.VerifyEmailSerializer,
                   responses={200: s.DetailSerializer})
    def post(self, request):
        ser = s.VerifyEmailSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        verify_email_token(ser.validated_data["token"], request=request)
        return Response({"detail": "Email verified. You can now sign in."})


class ResendVerificationView(PublicAPIView):
    throttle_classes = [ResendVerificationRateThrottle]

    @extend_schema(tags=["Auth"], summary="Resend verification email", request=s.EmailOnlySerializer,
                   responses={200: s.DetailSerializer, 503: s.DetailSerializer},
                   description=(
                       "Returns an identical 200 response whether or not the address is registered. "
                       "If a mail is actually attempted but SMTP delivery fails, returns 503 with "
                       "the error instead of falsely claiming success."
                   ))
    def post(self, request):
        ser = s.EmailOnlySerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            auth_service.resend_verification(email=ser.validated_data["email"])
        except EmailDeliveryError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        return Response({"detail": "If that address needs verification, an email is on its way."})


class PasswordResetRequestView(PublicAPIView):
    throttle_classes = [PasswordResetRateThrottle]

    @extend_schema(tags=["Auth"], summary="Request a password-reset email", request=s.EmailOnlySerializer,
                   responses={200: s.DetailSerializer},
                   description="Always returns 200, whether or not the address is registered.")
    def post(self, request):
        ser = s.EmailOnlySerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        auth_service.request_password_reset(request=request, email=ser.validated_data["email"])
        return Response({"detail": "If an account exists for that email, a reset link has been sent."})


class PasswordResetConfirmView(PublicAPIView):
    throttle_classes = [TokenConfirmRateThrottle]

    @extend_schema(tags=["Auth"], summary="Set a new password using an emailed link",
                   request=s.PasswordResetConfirmSerializer, responses={200: s.DetailSerializer},
                   description="Single-use. Also signs out every existing session and clears any login lock.")
    def post(self, request):
        ser = s.PasswordResetConfirmSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        auth_service.confirm_password_reset(request=request, **ser.validated_data)
        return Response({"detail": "Password updated. You can now sign in."})


class ChangePasswordView(APIView):
    @extend_schema(tags=["Auth"], summary="Change password", request=s.ChangePasswordSerializer,
                   responses={200: s.TokenPairSerializer},
                   description="Signs out all other sessions and returns a fresh token pair for this one.")
    def post(self, request):
        ser = s.ChangePasswordSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        tokens = auth_service.change_password(request=request, user=request.user, **ser.validated_data)
        return Response(tokens)


class MeView(APIView):
    @extend_schema(tags=["Auth"], summary="Current user, role, permissions and company",
                   responses={200: s.MeSerializer})
    def get(self, request):
        return Response(s.MeSerializer(request.user).data)

    @extend_schema(tags=["Auth"], summary="Update own profile", request=s.MeUpdateSerializer,
                   responses={200: s.MeSerializer})
    def patch(self, request):
        ser = s.MeUpdateSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        user = user_service.update_own_profile(request=request, user=request.user, data=ser.validated_data)
        return Response(s.MeSerializer(user).data)


# =============================================================== user management
class UserFilter(df.FilterSet):
    class Meta:
        model = User
        fields = {"role": ["exact"], "is_active": ["exact"], "is_email_verified": ["exact"]}


@extend_schema(tags=["Users"])
class UserViewSet(
    TenantScopedMixin, mixins.ListModelMixin, mixins.CreateModelMixin,
    mixins.RetrieveModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet,
):
    """
    Company-scoped user management. Every query is restricted to the caller's own company on the
    server; other companies' users are simply not reachable (404). Hard delete is not offered -
    deactivate instead, which preserves the audit trail.
    """

    queryset = User.objects.all()
    permission_classes = [IsAuthenticated, IsTenantUser, HasPermission, IsSameTenantObject]
    permission_map = {
        "list": Perm.USERS_VIEW,
        "retrieve": Perm.USERS_VIEW,
        "create": Perm.USERS_CREATE,
        "partial_update": Perm.USERS_UPDATE,
        "change_role": Perm.USERS_CHANGE_ROLE,
        "deactivate": Perm.USERS_DEACTIVATE,
        "activate": Perm.USERS_DEACTIVATE,
        "resend_invitation": Perm.USERS_CREATE,
        "assignable_roles": Perm.USERS_VIEW,
        "summary": Perm.USERS_VIEW,
    }
    http_method_names = ["get", "post", "patch", "head", "options"]
    filterset_class = UserFilter
    search_fields = ["email", "first_name", "last_name"]
    ordering_fields = ["first_name", "last_name", "email", "role", "created_at", "last_login"]
    ordering = ["first_name", "last_name"]

    def get_serializer_class(self):
        return {
            "create": s.UserCreateSerializer,
            "partial_update": s.UserUpdateSerializer,
            "change_role": s.RoleChangeSerializer,
        }.get(self.action, s.UserSerializer)

    @extend_schema(request=s.UserCreateSerializer, responses={201: s.UserSerializer},
                   summary="Invite a user into your company")
    def create(self, request, *args, **kwargs):
        ser = s.UserCreateSerializer(data=request.data, context={"request": request})
        ser.is_valid(raise_exception=True)
        user = user_service.create_company_user(request=request, actor=request.user, **ser.validated_data)
        return Response(s.UserSerializer(user).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=s.UserUpdateSerializer, responses={200: s.UserSerializer},
                   summary="Update a user's profile fields (not role, email or company)")
    def partial_update(self, request, *args, **kwargs):
        target = self.get_object()
        ser = s.UserUpdateSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        user = user_service.update_user_profile(
            request=request, actor=request.user, target=target, data=ser.validated_data
        )
        return Response(s.UserSerializer(user).data)

    @extend_schema(request=s.RoleChangeSerializer, responses={200: s.UserSerializer}, summary="Change a user's role")
    @action(detail=True, methods=["post"], url_path="change-role")
    def change_role(self, request, pk=None):
        target = self.get_object()
        ser = s.RoleChangeSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = user_service.change_user_role(
            request=request, actor=request.user, target=target, new_role=ser.validated_data["role"]
        )
        return Response(s.UserSerializer(user).data)

    @extend_schema(request=None, responses={200: s.UserSerializer}, summary="Deactivate (and sign out) a user")
    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        user = user_service.set_user_active(request=request, actor=request.user, target=self.get_object(), active=False)
        return Response(s.UserSerializer(user).data)

    @extend_schema(request=None, responses={200: s.UserSerializer}, summary="Reactivate a user")
    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        user = user_service.set_user_active(request=request, actor=request.user, target=self.get_object(), active=True)
        return Response(s.UserSerializer(user).data)

    @extend_schema(request=None, responses={200: s.UserSerializer}, summary="Resend an invitation email")
    @action(detail=True, methods=["post"], url_path="resend-invitation")
    def resend_invitation(self, request, pk=None):
        user = user_service.resend_invitation(request=request, actor=request.user, target=self.get_object())
        return Response(s.UserSerializer(user).data)

    @extend_schema(responses={200: s.RoleOptionSerializer(many=True)}, summary="Roles the caller may assign")
    @action(detail=False, methods=["get"], url_path="assignable-roles", pagination_class=None, filter_backends=[])
    def assignable_roles(self, request):
        roles = [{"value": r.value, "label": r.label} for r in Role if r in assignable_roles(request.user.role)]
        return Response(roles)

    @extend_schema(responses={200: s.UserSummarySerializer}, summary="Headcount summary for my company")
    @action(detail=False, methods=["get"], pagination_class=None, filter_backends=[])
    def summary(self, request):
        qs = self.get_queryset()  # tenant-scoped
        by_role = {r["role"]: r["n"] for r in qs.values("role").annotate(n=Count("id"))}
        active = qs.filter(is_active=True).count()
        total = qs.count()
        return Response({
            "total": total, "active": active, "inactive": total - active,
            "invitations_pending": qs.filter(password__startswith="!").count(),
            "by_role": by_role,
        })
