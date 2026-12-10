from apps.common.utils import get_client_ip, get_user_agent

from .models import AuditLog

_SENSITIVE = ("password", "token", "secret", "authorization", "otp", "signature")


def sanitize(value):
    """Recursively drop anything that looks like a credential before it is persisted."""
    if isinstance(value, dict):
        return {
            k: sanitize(v) for k, v in value.items() if not any(s in str(k).lower() for s in _SENSITIVE)
        }
    if isinstance(value, (list, tuple)):
        return [sanitize(v) for v in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def log_event(*, action, actor=None, company=None, target=None, metadata=None, request=None):
    """
    Record an audit event. Call it inside the same ``transaction.atomic`` block as the change it
    describes so the trail and the data can never disagree.
    """
    if company is None:
        company = getattr(actor, "company", None)
        if company is None and target is not None:
            company = target if target._meta.label == "companies.Company" else None
        if company is None and target is not None:
            company = getattr(target, "company", None)

    kwargs = {}
    if target is not None:
        kwargs.update(
            target_type=target._meta.label,
            target_id=str(target.pk),
            target_repr=str(target)[:200],
        )
    return AuditLog.objects.create(
        company=company,
        actor=actor if getattr(actor, "pk", None) else None,
        actor_email=getattr(actor, "email", "") if actor else "",
        action=action,
        metadata=sanitize(metadata or {}),
        ip_address=get_client_ip(request) if request is not None else None,
        user_agent=get_user_agent(request) if request is not None else "",
        **kwargs,
    )


def diff(before, after, fields):
    """{field: [old, new]} for changed fields only."""
    return {
        f: [before.get(f), after.get(f)] for f in fields if before.get(f) != after.get(f)
    }
