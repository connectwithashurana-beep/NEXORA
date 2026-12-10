import uuid

from django.db import models


class UUIDModel(models.Model):
    """UUID primary keys: non-enumerable IDs (defence in depth; isolation does NOT rely on this)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class TenantQuerySet(models.QuerySet):
    def for_company(self, company):
        """Restrict to one company. Fails closed (empty) when no company is supplied."""
        company_id = getattr(company, "pk", company)
        if company_id is None:
            return self.none()
        return self.filter(company_id=company_id)


class TenantModel(UUIDModel, TimeStampedModel):
    """
    Base class for every business record owned by a company (Phase 2+ modules inherit this).
    The company is set server-side from the authenticated user, never from request data.
    """

    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.PROTECT,
        related_name="%(app_label)s_%(class)s_set",
        db_index=True,
    )

    objects = TenantQuerySet.as_manager()

    class Meta:
        abstract = True
