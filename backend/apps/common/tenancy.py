"""Backend tenant enforcement for DRF views."""


class TenantScopedMixin:
    """
    Restricts a view's queryset to the authenticated user's company and injects the company on
    create. Put it BEFORE the DRF generic/viewset base class.

    * The tenant comes from ``request.user.company_id`` (loaded from the database by the
      authentication class) - never from the URL, query string, headers or body.
    * Fails closed: a user without a company (e.g. a Super Admin on a tenant endpoint) gets
      an empty queryset, so any detail lookup is a 404.
    * Cross-tenant IDs return 404 (not 403) so object existence is not leaked.
    """

    def get_queryset(self):
        queryset = super().get_queryset()
        if getattr(self, "swagger_fake_view", False):
            return queryset.none()
        user = self.request.user
        company_id = getattr(user, "company_id", None)
        if not user.is_authenticated or company_id is None:
            return queryset.none()
        return queryset.filter(company_id=company_id)

    def perform_create(self, serializer):
        serializer.save(company=self.request.user.company)
