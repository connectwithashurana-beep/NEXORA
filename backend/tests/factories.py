import itertools

from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.rbac import Role
from apps.companies.models import Company

PASSWORD = "Sup3r-Secret-Pass!42"
_seq = itertools.count(1)


def make_company(name=None, **kw):
    n = next(_seq)
    name = name or f"Company {n}"
    return Company.objects.create(name=name, email=kw.pop("email", f"contact{n}@company{n}.test"), **kw)


def make_user(company, role=Role.EMPLOYEE, *, email=None, verified=True, password=PASSWORD, **kw):
    n = next(_seq)
    return User.objects.create_user(
        email=email or f"user{n}@example.test",
        password=password,
        first_name=kw.pop("first_name", f"First{n}"),
        last_name=kw.pop("last_name", f"Last{n}"),
        company=company,
        role=role,
        is_email_verified=verified,
        email_verified_at=timezone.now() if verified else None,
        **kw,
    )


def make_super_admin(email=None, password=PASSWORD):
    n = next(_seq)
    return User.objects.create_superuser(
        email=email or f"root{n}@nexora.test", password=password, first_name="Root", last_name="Admin"
    )


def make_tenant(name=None):
    """A company with one user of every tenant role. Returns (company, {role: user})."""
    company = make_company(name)
    users = {role: make_user(company, role) for role in Role if role != Role.SUPER_ADMIN}
    return company, users
