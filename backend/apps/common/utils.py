import ipaddress

from django.conf import settings


def get_client_ip(request):
    """
    Client IP for audit/throttling. X-Forwarded-For is honoured ONLY when TRUSTED_PROXY_COUNT > 0,
    and then only the entry appended by our own outermost trusted proxy (counted from the right),
    so a client cannot spoof its address by sending its own header.
    """
    proxies = settings.TRUSTED_PROXY_COUNT
    candidate = None
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if proxies and xff:
        parts = [p.strip() for p in xff.split(",") if p.strip()]
        if len(parts) >= proxies:
            candidate = parts[-proxies]
    if candidate is None:
        candidate = request.META.get("REMOTE_ADDR")
    try:
        return str(ipaddress.ip_address(candidate))
    except (ValueError, TypeError):
        return None


def get_user_agent(request):
    return (request.META.get("HTTP_USER_AGENT") or "")[:300]
