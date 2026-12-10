import pytest

from apps.accounts.rbac import TENANT_ROLES, Role
from apps.companies.models import Company

from .conftest import API, client_for

pytestmark = pytest.mark.django_db
COMPANY = f"{API}/company/"


@pytest.mark.parametrize("role", TENANT_ROLES)
def test_every_tenant_role_can_view_own_company(tenant_a, role):
    r = client_for(tenant_a[1][role]).get(COMPANY)
    assert r.status_code == 200 and r.data["name"] == "Alpha Industries" and r.data["user_count"] == 8


@pytest.mark.parametrize("role,expected", [(Role.OWNER, 200), (Role.ADMIN, 200), (Role.HR_MANAGER, 403),
                                           (Role.FINANCE_MANAGER, 403), (Role.SALES_MANAGER, 403),
                                           (Role.INVENTORY_MANAGER, 403), (Role.PROJECT_MANAGER, 403), (Role.EMPLOYEE, 403)])
def test_only_owner_and_admin_edit_company(tenant_a, role, expected):
    assert client_for(tenant_a[1][role]).patch(COMPANY, {"phone": "+91 22 1234 5678"}).status_code == expected


def test_branding_and_regional_settings_update(tenant_a):
    r = client_for(tenant_a[1][Role.OWNER]).patch(COMPANY, {"primary_color": "#0F172A", "currency": "usd", "timezone": "America/New_York"})
    assert r.status_code == 200 and r.data["currency"] == "USD" and r.data["primary_color"] == "#0F172A"


@pytest.mark.parametrize("payload", [{"currency": "XXX"}, {"currency": "RUPEES"}, {"primary_color": "red"}, {"primary_color": "#12"},
                                     {"timezone": "Mars/Olympus"}, {"name": "x"}, {"email": "nope"}, {"phone": "call me"}])
def test_invalid_settings_rejected(tenant_a, payload):
    assert client_for(tenant_a[1][Role.OWNER]).patch(COMPANY, payload).status_code == 400


def test_system_fields_cannot_be_edited_by_tenants(tenant_a):
    company = tenant_a[0]
    slug = company.slug
    r = client_for(tenant_a[1][Role.OWNER]).patch(COMPANY, {"slug": "stolen", "status": "suspended", "id": "x", "name": "Fine Name"})
    assert r.status_code == 200
    company.refresh_from_db()
    assert company.slug == slug and company.status == Company.Status.ACTIVE and company.name == "Fine Name"


def test_put_and_delete_are_not_available(tenant_a):
    c = client_for(tenant_a[1][Role.OWNER])
    assert c.put(COMPANY, {"name": "x"}).status_code in (403, 405)
    assert c.delete(COMPANY).status_code in (403, 405)
    assert Company.objects.filter(pk=tenant_a[0].pk).exists()
