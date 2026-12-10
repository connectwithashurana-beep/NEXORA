from datetime import timedelta

from django.db import transaction
from django.db.models import Count
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.accounts.permissions import HasPermission, IsSuperAdmin, IsTenantUser
from apps.accounts.rbac import Perm
from apps.audit.actions import Action
from apps.audit.services import diff, log_event

from .models import Company
from .serializers import (
    CompanySerializer, CompanyUpdateSerializer, PlatformCompanySerializer, PlatformOverviewSerializer,
    SuspendSerializer,
)

EDITABLE = ("name", "email", "phone", "address", "currency", "timezone", "primary_color")


class CurrentCompanyView(APIView):
    """
    The caller's own company. There is deliberately no company id in the URL: the tenant is the
    authenticated user's company, so there is nothing to tamper with.
    """

    permission_classes = [IsAuthenticated, IsTenantUser, HasPermission]
    permission_map = {"get": Perm.COMPANY_VIEW, "patch": Perm.COMPANY_UPDATE}

    @extend_schema(tags=["Company"], summary="Get my company", responses={200: CompanySerializer})
    def get(self, request):
        return Response(CompanySerializer(request.user.company).data)

    @extend_schema(tags=["Company"], summary="Update my company's settings & branding",
                   request=CompanyUpdateSerializer, responses={200: CompanySerializer})
    def patch(self, request):
        ser = CompanyUpdateSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        with transaction.atomic():
            company = Company.objects.select_for_update().get(pk=request.user.company_id)
            before = {f: getattr(company, f) for f in EDITABLE}
            for field, value in ser.validated_data.items():
                setattr(company, field, value)
            company.save()
            after = {f: getattr(company, f) for f in EDITABLE}
            changes = diff(before, after, EDITABLE)
            if changes:
                log_event(action=Action.COMPANY_UPDATED, actor=request.user, company=company,
                          target=company, metadata={"changes": changes}, request=request)
        return Response(CompanySerializer(company).data)


# ------------------------------------------------------------------ platform
@extend_schema(tags=["Platform"])
class PlatformCompanyViewSet(viewsets.ReadOnlyModelViewSet):
    """Super Admin only. The one explicit, audited way to see across tenants."""

    permission_classes = [IsAuthenticated, IsSuperAdmin]
    queryset = Company.objects.annotate(user_count=Count("users")).order_by("-created_at")
    serializer_class = PlatformCompanySerializer
    filterset_fields = ["status"]
    search_fields = ["name", "slug", "email"]
    ordering_fields = ["name", "created_at", "user_count"]

    @extend_schema(request=SuspendSerializer, responses={200: PlatformCompanySerializer},
                   summary="Suspend a company (blocks all of its users immediately)")
    @action(detail=True, methods=["post"])
    def suspend(self, request, pk=None):
        ser = SuspendSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        with transaction.atomic():
            company = Company.objects.select_for_update().get(pk=self.get_object().pk)
            company.suspend(ser.validated_data["reason"])
            company.save(update_fields=["status", "suspended_at", "suspension_reason", "updated_at"])
            log_event(action=Action.COMPANY_SUSPENDED, actor=request.user, company=company, target=company,
                      metadata={"reason": ser.validated_data["reason"]}, request=request)
        return Response(PlatformCompanySerializer(self.get_queryset().get(pk=company.pk)).data)

    @extend_schema(request=None, responses={200: PlatformCompanySerializer}, summary="Reactivate a company")
    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        with transaction.atomic():
            company = Company.objects.select_for_update().get(pk=self.get_object().pk)
            company.reactivate()
            company.save(update_fields=["status", "suspended_at", "suspension_reason", "updated_at"])
            log_event(action=Action.COMPANY_ACTIVATED, actor=request.user, company=company,
                      target=company, request=request)
        return Response(PlatformCompanySerializer(self.get_queryset().get(pk=company.pk)).data)


class PlatformOverviewView(APIView):
    permission_classes = [IsAuthenticated, IsSuperAdmin]

    @extend_schema(tags=["Platform"], summary="Platform-wide counts (real database aggregates)",
                   responses={200: PlatformOverviewSerializer})
    def get(self, request):
        since = timezone.now() - timedelta(days=30)
        companies = Company.objects.all()
        tenant_users = User.objects.filter(company__isnull=False)
        return Response({
            "companies_total": companies.count(),
            "companies_active": companies.filter(status=Company.Status.ACTIVE).count(),
            "companies_suspended": companies.filter(status=Company.Status.SUSPENDED).count(),
            "companies_new_30d": companies.filter(created_at__gte=since).count(),
            "users_total": tenant_users.count(),
            "users_active": tenant_users.filter(is_active=True).count(),
        })
