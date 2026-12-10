import json

import pytest
from django.urls import reverse
from rest_framework.schemas.generators import EndpointEnumerator

from apps.accounts.rbac import Role

from .conftest import API, client_for
from .factories import PASSWORD

pytestmark = pytest.mark.django_db

# The COMPLETE list of endpoints reachable without authentication. Adding a public endpoint
# requires editing this list on purpose - i.e. a conscious security decision in code review.
PUBLIC = {
    "/healthz/",
    "/api/docs/", "/api/redoc/",
    "/api/schema/",  # OpenAPI document is public by design (contains no data); restrict at the proxy if desired
    f"{API}/auth/register-company/", f"{API}/auth/login/", f"{API}/auth/token/refresh/",
    f"{API}/auth/verify-email/", f"{API}/auth/resend-verification/",
    f"{API}/auth/password-reset/", f"{API}/auth/password-reset/confirm/",
}
UUID = "00000000-0000-0000-0000-000000000000"


def _endpoints():
    for path, method, _cb in EndpointEnumerator().get_api_endpoints():
        if method in ("OPTIONS", "HEAD"):
            continue
        yield path.replace("{id}", UUID).replace("{pk}", UUID), method


def test_every_non_public_endpoint_rejects_anonymous_requests(anon):
    seen_public, checked = set(), 0
    for path, method in _endpoints():
        r = getattr(anon, method.lower())(path, {})
        if path in PUBLIC:
            seen_public.add(path)
            assert r.status_code not in (401, 403), f"public {method} {path} unexpectedly denied: {r.status_code}"
        else:
            assert r.status_code == 401, f"{method} {path} is reachable without authentication ({r.status_code})"
            checked += 1
    assert checked >= 20
    assert seen_public == PUBLIC, f"public endpoint list drifted: {seen_public ^ PUBLIC}"


# Authorization matrix: (method, path) -> roles that MUST succeed. Every other tenant role must get 403.
MATRIX = {
    ("get", f"{API}/users/"): {Role.OWNER, Role.ADMIN, Role.HR_MANAGER},
    ("post", f"{API}/users/"): {Role.OWNER, Role.ADMIN},
    ("get", f"{API}/audit-logs/"): {Role.OWNER, Role.ADMIN},
    ("get", f"{API}/company/"): {r for r in Role if r != Role.SUPER_ADMIN},
    ("patch", f"{API}/company/"): {Role.OWNER, Role.ADMIN},
    ("get", f"{API}/auth/me/"): {r for r in Role if r != Role.SUPER_ADMIN},
}


@pytest.mark.parametrize("method,path", list(MATRIX))
def test_authorization_matrix(tenant_a, method, path):
    for role in (r for r in Role if r != Role.SUPER_ADMIN):
        body = ({"email": f"new-{role.value}@x.test", "first_name": "M", "role": "employee"} if method == "post"
                else {"phone": "+91 11 2222 3333"} if method == "patch" else None)
        status = getattr(client_for(tenant_a[1][role]), method)(path, body, format="json").status_code
        if role in MATRIX[(method, path)]:
            assert status < 300, f"{role} should be allowed on {method} {path}, got {status}"
        else:
            assert status == 403, f"{role} should be denied on {method} {path}, got {status}"


def test_password_material_never_appears_in_any_api_response(tenant_a):
    c = client_for(tenant_a[1][Role.OWNER])
    blob = ""
    for path in (f"{API}/users/?page_size=100", f"{API}/auth/me/", f"{API}/audit-logs/?page_size=100", f"{API}/company/"):
        blob += c.get(path).content.decode()
    for needle in ("pbkdf2", "md5$", "argon2", PASSWORD, '"password"', "token_version", "failed_login_attempts", "locked_until"):
        assert needle not in blob, f"leaked: {needle}"


def test_unexpected_errors_return_generic_json_without_internals(tenant_a, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("SECRET_INTERNAL_DETAIL /srv/app/file.py")
    monkeypatch.setattr("apps.accounts.views.UserViewSet.get_queryset", boom)
    r = client_for(tenant_a[1][Role.OWNER]).get(f"{API}/users/")
    assert r.status_code == 500 and r.json() == {"detail": "An unexpected error occurred.", "code": "server_error"}


def test_security_headers(anon):
    r = anon.get("/healthz/")
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"
    assert r.headers["Content-Type"].startswith("application/json")


def test_cors_allows_only_the_configured_frontend_origin(anon, settings):
    ok = anon.get("/healthz/", HTTP_ORIGIN=settings.FRONTEND_URL)
    evil = anon.get("/healthz/", HTTP_ORIGIN="https://evil.example")
    assert ok.headers.get("Access-Control-Allow-Origin") == settings.FRONTEND_URL
    assert "Access-Control-Allow-Origin" not in evil.headers
    assert "Access-Control-Allow-Credentials" not in ok.headers


def test_stored_markup_is_returned_as_inert_json(tenant_a):
    c = client_for(tenant_a[1][Role.OWNER])
    c.patch(f"{API}/auth/me/", {"first_name": "<script>alert(1)</script>"})
    r = c.get(f"{API}/auth/me/")
    assert r.headers["Content-Type"].startswith("application/json") and r.headers["X-Content-Type-Options"] == "nosniff"
    assert json.loads(r.content)["first_name"] == "<script>alert(1)</script>"  # escaped by the SPA, never rendered raw


def test_health_endpoint_reports_database(anon):
    assert anon.get("/healthz/").json() == {"status": "ok"}


def test_openapi_schema_generates_and_documents_every_phase1_area(anon):
    r = anon.get(reverse("schema"), {"format": "json"})
    assert r.status_code == 200
    paths = json.loads(r.content)["paths"]
    for fragment in ("/auth/login/", "/auth/register-company/", "/auth/token/refresh/", "/auth/password-reset/confirm/",
                     "/users/", "/users/{id}/change-role/", "/company/", "/audit-logs/", "/platform/companies/", "/platform/overview/"):
        assert any(fragment in p for p in paths), f"{fragment} missing from OpenAPI schema"


def test_swagger_ui_and_redoc_render(anon):
    assert anon.get("/api/docs/").status_code == 200 and anon.get("/api/redoc/").status_code == 200
