from django_filters import rest_framework as df
from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from apps.accounts.permissions import HasPermission, IsSameTenantObject, IsSuperAdmin, IsTenantUser
from apps.accounts.rbac import Perm
from apps.common.tenancy import TenantScopedMixin

from .models import AuditLog
from .serializers import AuditLogSerializer


class AuditLogFilter(df.FilterSet):
    created_after = df.IsoDateTimeFilter(field_name="created_at", lookup_expr="gte")
    created_before = df.IsoDateTimeFilter(field_name="created_at", lookup_expr="lte")
    action_prefix = df.CharFilter(field_name="action", lookup_expr="startswith")

    class Meta:
        model = AuditLog
        fields = ["action", "actor", "target_type", "target_id"]


@extend_schema(tags=["Audit"], summary="Audit trail for my company")
class AuditLogViewSet(TenantScopedMixin, viewsets.ReadOnlyModelViewSet):
    queryset = AuditLog.objects.select_related("actor")
    serializer_class = AuditLogSerializer
    permission_classes = [IsAuthenticated, IsTenantUser, HasPermission, IsSameTenantObject]
    permission_map = {"list": Perm.AUDIT_VIEW, "retrieve": Perm.AUDIT_VIEW}
    filterset_class = AuditLogFilter
    search_fields = ["actor_email", "target_repr", "action"]
    ordering_fields = ["created_at", "action"]
    ordering = ["-created_at"]


class PlatformAuditLogFilter(AuditLogFilter):
    class Meta(AuditLogFilter.Meta):
        fields = [*AuditLogFilter.Meta.fields, "company"]


@extend_schema(tags=["Platform"], summary="Platform-wide audit trail (Super Admin)")
class PlatformAuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AuditLog.objects.select_related("actor", "company")
    serializer_class = AuditLogSerializer
    permission_classes = [IsAuthenticated, IsSuperAdmin]
    filterset_class = PlatformAuditLogFilter
    search_fields = ["actor_email", "target_repr", "action"]
    ordering = ["-created_at"]
