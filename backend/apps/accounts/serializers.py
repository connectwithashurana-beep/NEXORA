from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenRefreshSerializer

from apps.companies.models import Company

from .authentication import load_user_for_token
from .models import User, phone_validator
from .rbac import assignable_roles
from .services.auth import validate_new_password

password_field = lambda **kw: serializers.CharField(  # noqa: E731
    write_only=True, trim_whitespace=False, max_length=128, style={"input_type": "password"}, **kw
)


# ---------------------------------------------------------------- shared output
class CompanySummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Company
        fields = ["id", "name", "slug", "currency", "timezone", "primary_color", "status"]
        read_only_fields = fields


class MeSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)
    role_display = serializers.CharField(source="get_role_display", read_only=True)
    permissions = serializers.SerializerMethodField()
    company = CompanySummarySerializer(read_only=True)

    class Meta:
        model = User
        fields = [
            "id", "email", "first_name", "last_name", "full_name", "phone", "role", "role_display",
            "permissions", "is_email_verified", "company", "last_login", "created_at",
        ]
        read_only_fields = fields

    def get_permissions(self, obj) -> list[str]:
        return sorted(obj.permission_set)


class MeUpdateSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=80, required=False)
    last_name = serializers.CharField(max_length=80, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True, validators=[phone_validator])


class TokenPairSerializer(serializers.Serializer):
    access = serializers.CharField()
    refresh = serializers.CharField()


class LoginResponseSerializer(TokenPairSerializer):
    user = MeSerializer()


class DetailSerializer(serializers.Serializer):
    detail = serializers.CharField()


# ---------------------------------------------------------------- auth inputs
class CompanyRegistrationSerializer(serializers.Serializer):
    company_name = serializers.CharField(min_length=2, max_length=200)
    first_name = serializers.CharField(max_length=80)
    last_name = serializers.CharField(max_length=80, required=False, allow_blank=True, default="")
    email = serializers.EmailField(max_length=254)
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True, default="", validators=[phone_validator])
    password = password_field()

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    def validate(self, attrs):
        probe = User(email=attrs["email"], first_name=attrs["first_name"], last_name=attrs.get("last_name", ""))
        try:
            validate_new_password(attrs["password"], probe)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({"password": exc.detail})
        return attrs


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    password = password_field()


class RefreshInputSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class NexoraTokenRefreshSerializer(TokenRefreshSerializer):
    """Refresh that re-validates current server state (active user, token version, company status)."""

    def validate(self, attrs):
        token = self.token_class(attrs["refresh"])  # signature, expiry, blacklist
        load_user_for_token(token)
        return super().validate(attrs)


class VerifyEmailSerializer(serializers.Serializer):
    token = serializers.CharField()


class EmailOnlySerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = password_field()


class ChangePasswordSerializer(serializers.Serializer):
    old_password = password_field()
    new_password = password_field()


# ---------------------------------------------------------------- user management
class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)
    role_display = serializers.CharField(source="get_role_display", read_only=True)
    invitation_pending = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id", "email", "first_name", "last_name", "full_name", "phone", "role", "role_display",
            "is_active", "is_email_verified", "invitation_pending", "last_login", "created_at",
        ]
        read_only_fields = fields

    def get_invitation_pending(self, obj) -> bool:
        return not obj.has_usable_password()


class UserCreateSerializer(serializers.Serializer):
    """No company / is_staff / is_superuser fields exist here, so none can be supplied."""

    email = serializers.EmailField(max_length=254)
    first_name = serializers.CharField(max_length=80)
    last_name = serializers.CharField(max_length=80, required=False, allow_blank=True, default="")
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True, default="", validators=[phone_validator])
    role = serializers.CharField()

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value

    def validate_role(self, value):
        actor = self.context["request"].user
        if value not in assignable_roles(actor.role):
            raise serializers.ValidationError("You are not allowed to assign this role.")
        return value


class UserUpdateSerializer(MeUpdateSerializer):
    pass


class RoleChangeSerializer(serializers.Serializer):
    role = serializers.CharField()


class RoleOptionSerializer(serializers.Serializer):
    value = serializers.CharField()
    label = serializers.CharField()


class UserSummarySerializer(serializers.Serializer):
    total = serializers.IntegerField()
    active = serializers.IntegerField()
    inactive = serializers.IntegerField()
    invitations_pending = serializers.IntegerField()
    by_role = serializers.DictField(child=serializers.IntegerField())
