from zoneinfo import available_timezones

from django.conf import settings
from rest_framework import serializers

from .models import Company, hex_color_validator, phone_validator


class CompanySerializer(serializers.ModelSerializer):
    """Own-company profile. slug, status and ownership are read-only: not editable by tenants."""

    user_count = serializers.SerializerMethodField()

    class Meta:
        model = Company
        fields = [
            "id", "name", "slug", "email", "phone", "address", "currency", "timezone",
            "primary_color", "status", "user_count", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "slug", "status", "user_count", "created_at", "updated_at"]

    def get_user_count(self, obj) -> int:
        return obj.users.count()


class CompanyUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(min_length=2, max_length=200, required=False)
    email = serializers.EmailField(required=False)
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True, validators=[phone_validator])
    address = serializers.CharField(max_length=1000, required=False, allow_blank=True)
    currency = serializers.CharField(max_length=3, required=False)
    timezone = serializers.CharField(max_length=63, required=False)
    primary_color = serializers.CharField(max_length=7, required=False, validators=[hex_color_validator])

    def validate_currency(self, value):
        value = value.upper()
        if value not in settings.SUPPORTED_CURRENCIES:
            raise serializers.ValidationError(f"Unsupported currency. Choose one of: {', '.join(settings.SUPPORTED_CURRENCIES)}.")
        return value

    def validate_timezone(self, value):
        if value not in available_timezones():
            raise serializers.ValidationError("Unknown timezone (use an IANA name such as Asia/Kolkata).")
        return value


class PlatformCompanySerializer(serializers.ModelSerializer):
    user_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Company
        fields = [
            "id", "name", "slug", "email", "currency", "status", "suspended_at",
            "suspension_reason", "user_count", "created_at",
        ]
        read_only_fields = fields


class SuspendSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=300)


class PlatformOverviewSerializer(serializers.Serializer):
    companies_total = serializers.IntegerField()
    companies_active = serializers.IntegerField()
    companies_suspended = serializers.IntegerField()
    companies_new_30d = serializers.IntegerField()
    users_total = serializers.IntegerField()
    users_active = serializers.IntegerField()
