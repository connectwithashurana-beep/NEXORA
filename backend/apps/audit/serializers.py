from rest_framework import serializers

from .models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = [
            "id", "company", "actor", "actor_email", "action", "target_type", "target_id",
            "target_repr", "metadata", "ip_address", "created_at",
        ]
        read_only_fields = fields
