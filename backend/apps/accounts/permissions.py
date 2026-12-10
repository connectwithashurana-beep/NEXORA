from rest_framework.permissions import BasePermission


class IsTenantUser(BasePermission):
    """Authenticated member of a company. Super Admins (no company) are deliberately excluded."""

    message = "Company membership required."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user and user.is_authenticated and user.is_active
            and not user.is_super_admin and user.company_id is not None
        )


class HasPermission(BasePermission):
    """
    Granular RBAC. The view declares ``permission_map = {action_or_method: Perm.X}``.
    Fails closed: an action that is not in the map is denied.
    """

    message = "You do not have permission to perform this action."

    def has_permission(self, request, view):
        permission_map = getattr(view, "permission_map", None) or {}
        key = getattr(view, "action", None) or request.method.lower()
        required = permission_map.get(key)
        if required is None:
            return False
        return bool(request.user and request.user.is_authenticated and request.user.can(required))


class IsSameTenantObject(BasePermission):
    """Object-level defence in depth: the object must belong to the caller's company."""

    message = "You cannot access this resource."

    def has_object_permission(self, request, view, obj):
        user_company = request.user.company_id
        if user_company is None:
            return False
        if obj._meta.label == "companies.Company":
            return obj.pk == user_company
        return getattr(obj, "company_id", None) == user_company


class IsSuperAdmin(BasePermission):
    """
    Explicit platform access. Requires the super_admin role AND both staff flags; the database
    constraints guarantee those flags can only exist on super admins. Tenant users - whatever
    their role - never pass this check, and super admins never pass IsTenantUser.
    """

    message = "Platform administrator access required."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user and user.is_authenticated and user.is_active and user.is_super_admin
            and user.is_superuser and user.is_staff
        )
