from django.conf import settings
from django.contrib import admin
from django.db import connection
from django.http import JsonResponse
from django.urls import include, path
from drf_spectacular.utils import extend_schema
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from rest_framework.decorators import api_view, authentication_classes, permission_classes, throttle_classes
from rest_framework.routers import DefaultRouter

from apps.accounts import views as acc
from apps.audit.views import AuditLogViewSet, PlatformAuditLogViewSet
from apps.companies.views import CurrentCompanyView, PlatformCompanyViewSet, PlatformOverviewView


@extend_schema(tags=["System"], summary="Liveness / database check", responses={200: dict})
@api_view(["GET"])
@authentication_classes([])
@permission_classes([])
@throttle_classes([])
def health(request):
    try:
        with connection.cursor() as cur:
            cur.execute("SELECT 1")
        return JsonResponse({"status": "ok"})
    except Exception:
        return JsonResponse({"status": "unavailable"}, status=503)


router = DefaultRouter()
router.register("users", acc.UserViewSet, basename="user")
router.register("audit-logs", AuditLogViewSet, basename="audit-log")
router.register("platform/companies", PlatformCompanyViewSet, basename="platform-company")
router.register("platform/audit-logs", PlatformAuditLogViewSet, basename="platform-audit-log")

auth_patterns = [
    path("register-company/", acc.RegisterCompanyView.as_view(), name="register-company"),
    path("login/", acc.LoginView.as_view(), name="login"),
    path("token/refresh/", acc.RefreshView.as_view(), name="token-refresh"),
    path("logout/", acc.LogoutView.as_view(), name="logout"),
    path("logout-all/", acc.LogoutAllView.as_view(), name="logout-all"),
    path("verify-email/", acc.VerifyEmailView.as_view(), name="verify-email"),
    path("resend-verification/", acc.ResendVerificationView.as_view(), name="resend-verification"),
    path("password-reset/", acc.PasswordResetRequestView.as_view(), name="password-reset"),
    path("password-reset/confirm/", acc.PasswordResetConfirmView.as_view(), name="password-reset-confirm"),
    path("change-password/", acc.ChangePasswordView.as_view(), name="change-password"),
    path("me/", acc.MeView.as_view(), name="me"),
]

urlpatterns = [
    path("healthz/", health, name="health"),
    path("api/schema/", SpectacularAPIView.as_view(permission_classes=[], authentication_classes=[]), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    path("api/v1/auth/", include(auth_patterns)),
    path("api/v1/company/", CurrentCompanyView.as_view(), name="company"),
    path("api/v1/platform/overview/", PlatformOverviewView.as_view(), name="platform-overview"),
    path("api/v1/", include(router.urls)),
]

if settings.DJANGO_ADMIN_ENABLED:
    urlpatterns.append(path("admin/", admin.site.urls))
