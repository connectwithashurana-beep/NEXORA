from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
from django.utils import timezone

from apps.common.models import TimeStampedModel, UUIDModel

from .managers import UserManager
from .rbac import Role, permissions_for, rank_of

phone_validator = RegexValidator(r"^\+?[0-9\s\-()]{7,20}$", "Enter a valid phone number.")


class User(UUIDModel, TimeStampedModel, AbstractBaseUser, PermissionsMixin):
    """
    Custom user. Tenant membership is the ``company`` FK; role is the user's single RBAC role.

    Invariants enforced by the DATABASE (not just application code):
      * role == super_admin  <=>  company IS NULL
      * is_superuser / is_staff only for super admins
      * at most one Company Owner per company
      * email unique, case-insensitive
    """

    email = models.EmailField(max_length=254, unique=True)
    first_name = models.CharField(max_length=80)
    last_name = models.CharField(max_length=80, blank=True)
    phone = models.CharField(max_length=20, blank=True, validators=[phone_validator])

    company = models.ForeignKey(
        "companies.Company", null=True, blank=True, on_delete=models.PROTECT, related_name="users"
    )
    role = models.CharField(max_length=24, choices=Role.choices, default=Role.EMPLOYEE)

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_email_verified = models.BooleanField(default=False)
    email_verified_at = models.DateTimeField(null=True, blank=True)

    # Session / brute-force controls
    token_version = models.PositiveIntegerField(default=0)  # bump => every issued JWT is dead
    failed_login_attempts = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    password_changed_at = models.DateTimeField(null=True, blank=True)
    last_login_ip = models.GenericIPAddressField(null=True, blank=True)

    created_by = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name"]

    class Meta:
        ordering = ["first_name", "last_name", "email"]
        constraints = [
            models.UniqueConstraint(Lower("email"), name="user_email_ci_unique"),
            models.CheckConstraint(
                condition=(
                    Q(role=Role.SUPER_ADMIN, company__isnull=True)
                    | (~Q(role=Role.SUPER_ADMIN) & Q(company__isnull=False))
                ),
                name="user_company_iff_not_super_admin",
            ),
            models.CheckConstraint(
                condition=Q(is_superuser=False, is_staff=False) | Q(role=Role.SUPER_ADMIN),
                name="user_staff_flags_only_super_admin",
            ),
            models.UniqueConstraint(
                fields=["company"], condition=Q(role=Role.OWNER), name="user_one_owner_per_company"
            ),
        ]
        indexes = [
            models.Index(fields=["company", "role"], name="user_company_role_idx"),
            models.Index(fields=["company", "is_active"], name="user_company_active_idx"),
        ]

    def __str__(self):
        return self.email

    def save(self, *args, **kwargs):
        self.email = UserManager.normalize_email_address(self.email)
        super().save(*args, **kwargs)

    # ---- convenience / RBAC ------------------------------------------------
    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def is_super_admin(self):
        return self.role == Role.SUPER_ADMIN

    @property
    def rank(self):
        return rank_of(self.role)

    @property
    def permission_set(self):
        return permissions_for(self.role)

    def can(self, permission):
        return self.is_active and permission in self.permission_set

    @property
    def is_locked(self):
        return bool(self.locked_until and self.locked_until > timezone.now())

    def revoke_all_sessions(self):
        """Invalidate every access/refresh token issued so far (caller must save)."""
        self.token_version += 1
