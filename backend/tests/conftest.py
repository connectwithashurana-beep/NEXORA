import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.accounts.tokens import issue_token_pair

from .factories import make_super_admin, make_tenant

API = "/api/v1"


@pytest.fixture(autouse=True)
def _fresh_cache():
    cache.clear()
    yield
    cache.clear()


def client_for(user):
    """APIClient authenticated with a REAL signed JWT (exercises the full auth path)."""
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {issue_token_pair(user)['access']}")
    return client


@pytest.fixture
def anon():
    return APIClient()


@pytest.fixture
def tenant_a():
    return make_tenant("Alpha Industries")


@pytest.fixture
def tenant_b():
    return make_tenant("Bravo Traders")


@pytest.fixture
def super_admin():
    return make_super_admin()
