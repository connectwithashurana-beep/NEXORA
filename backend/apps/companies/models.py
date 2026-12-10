import secrets

from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone
from django.utils.text import slugify

from apps.common.models import TimeStampedModel, UUIDModel

hex_color_validator = RegexValidator(r"^#[0-9A-Fa-f]{6}$", "Enter a color like #1E3A8A.")
currency_validator = RegexValidator(r"^[A-Z]{3}$", "Use a 3-letter ISO currency code, e.g. INR.")
phone_validator = RegexValidator(r"^\+?[0-9\s\-()]{7,20}$", "Enter a valid phone number.")


class Company(UUIDModel, TimeStampedModel):
    """A tenant. Every business record in later phases hangs off exactly one company."""

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"

    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=80, unique=True, editable=False)
    email = models.EmailField()
    phone = models.CharField(max_length=20, blank=True, validators=[phone_validator])
    address = models.TextField(blank=True)
    currency = models.CharField(max_length=3, default="INR", validators=[currency_validator])
    timezone = models.CharField(max_length=63, default="Asia/Kolkata")
    primary_color = models.CharField(max_length=7, default="#1E3A8A", validators=[hex_color_validator])
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    suspended_at = models.DateTimeField(null=True, blank=True)
    suspension_reason = models.CharField(max_length=300, blank=True)

    class Meta:
        verbose_name_plural = "companies"
        ordering = ["-created_at"]

    def __str__(self):
        return self.name

    @property
    def is_active(self):
        return self.status == self.Status.ACTIVE

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name)[:60] or "company"
            candidate = base
            while Company.objects.filter(slug=candidate).exists():
                candidate = f"{base}-{secrets.token_hex(3)}"
            self.slug = candidate
        super().save(*args, **kwargs)

    def suspend(self, reason=""):
        self.status = self.Status.SUSPENDED
        self.suspended_at = timezone.now()
        self.suspension_reason = reason[:300]

    def reactivate(self):
        self.status = self.Status.ACTIVE
        self.suspended_at = None
        self.suspension_reason = ""
