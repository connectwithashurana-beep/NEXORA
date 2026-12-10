from django.db import IntegrityError, transaction
from rest_framework import serializers

from apps.accounts import emails
from apps.accounts.models import User
from apps.accounts.rbac import Role
from apps.audit.actions import Action
from apps.audit.services import log_event
from apps.companies.models import Company


def register_company(*, request, company_name, email, password, first_name, last_name="", phone=""):
    """
    Create a company and its Owner atomically. The role is fixed to OWNER here - there is no
    code path from request data to any other role - and the company is brand new, so a caller can
    never attach themselves to an existing tenant.
    """
    try:
        with transaction.atomic():
            company = Company.objects.create(name=company_name, email=email, phone=phone)
            owner = User.objects.create_user(
                email=email,
                password=password,
                first_name=first_name,
                last_name=last_name,
                phone=phone,
                company=company,
                role=Role.OWNER,
            )
            log_event(
                action=Action.COMPANY_REGISTERED,
                actor=owner,
                company=company,
                target=company,
                metadata={"owner_email": owner.email},
                request=request,
            )
    except IntegrityError:  # concurrent registration with the same email
        raise serializers.ValidationError({"email": ["An account with this email already exists."]})

    emails.send_verification_email(owner)
    return owner
