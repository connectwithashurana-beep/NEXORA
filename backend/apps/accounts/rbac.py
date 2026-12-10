"""
Role-based access control - single source of truth.

* Permissions are code-defined strings; the matrix below is what the API enforces.
* Roles also have a *rank*. Rank limits who may create / modify / deactivate whom, which is what
  prevents privilege escalation (nobody can grant or touch a role at or above their own).
* SUPER_ADMIN is a platform role: it holds NO tenant permissions. It reaches company data only
  through the explicit /api/v1/platform/ endpoints.
"""
from django.db import models


class Role(models.TextChoices):
    SUPER_ADMIN = "super_admin", "Super Admin"
    OWNER = "owner", "Company Owner"
    ADMIN = "admin", "Company Admin"
    HR_MANAGER = "hr_manager", "HR Manager"
    FINANCE_MANAGER = "finance_manager", "Finance Manager"
    SALES_MANAGER = "sales_manager", "Sales Manager"
    INVENTORY_MANAGER = "inventory_manager", "Inventory Manager"
    PROJECT_MANAGER = "project_manager", "Project Manager"
    EMPLOYEE = "employee", "Employee"


class Perm:
    COMPANY_VIEW = "company.view"
    COMPANY_UPDATE = "company.update"
    USERS_VIEW = "users.view"
    USERS_CREATE = "users.create"
    USERS_UPDATE = "users.update"
    USERS_CHANGE_ROLE = "users.change_role"
    USERS_DEACTIVATE = "users.deactivate"
    AUDIT_VIEW = "audit.view"

    ALL = frozenset(
        {
            COMPANY_VIEW, COMPANY_UPDATE, USERS_VIEW, USERS_CREATE,
            USERS_UPDATE, USERS_CHANGE_ROLE, USERS_DEACTIVATE, AUDIT_VIEW,
        }
    )


ROLE_RANK = {
    Role.SUPER_ADMIN: 100,
    Role.OWNER: 90,
    Role.ADMIN: 80,
    Role.HR_MANAGER: 50,
    Role.FINANCE_MANAGER: 50,
    Role.SALES_MANAGER: 50,
    Role.INVENTORY_MANAGER: 50,
    Role.PROJECT_MANAGER: 50,
    Role.EMPLOYEE: 10,
}

_BASIC = frozenset({Perm.COMPANY_VIEW})

ROLE_PERMISSIONS = {
    Role.SUPER_ADMIN: frozenset(),  # platform role: explicit /platform/ endpoints only
    Role.OWNER: Perm.ALL,
    Role.ADMIN: Perm.ALL,
    Role.HR_MANAGER: _BASIC | {Perm.USERS_VIEW},
    Role.FINANCE_MANAGER: _BASIC,
    Role.SALES_MANAGER: _BASIC,
    Role.INVENTORY_MANAGER: _BASIC,
    Role.PROJECT_MANAGER: _BASIC,
    Role.EMPLOYEE: _BASIC,
}

TENANT_ROLES = [r for r in Role if r != Role.SUPER_ADMIN]


def rank_of(role):
    return ROLE_RANK.get(role, 0)


def permissions_for(role):
    return ROLE_PERMISSIONS.get(role, frozenset())


def role_has_permission(role, permission):
    return permission in permissions_for(role)


def assignable_roles(actor_role):
    """Tenant roles an actor may grant: strictly below their own rank, never SUPER_ADMIN."""
    if not role_has_permission(actor_role, Perm.USERS_CHANGE_ROLE):
        return []
    return [r for r in TENANT_ROLES if rank_of(r) < rank_of(actor_role)]
