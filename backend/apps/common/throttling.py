from rest_framework.throttling import SimpleRateThrottle


class _IPScopedThrottle(SimpleRateThrottle):
    """Throttle unauthenticated sensitive endpoints per client IP (see get_client_ip / NUM_PROXIES)."""

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class LoginRateThrottle(_IPScopedThrottle):
    scope = "login"


class RegisterRateThrottle(_IPScopedThrottle):
    scope = "register"


class PasswordResetRateThrottle(_IPScopedThrottle):
    scope = "password_reset"


class ResendVerificationRateThrottle(_IPScopedThrottle):
    """Per-IP limit on verification-email resends (prevents mail bombs)."""
    scope = "resend_verification"


class TokenConfirmRateThrottle(_IPScopedThrottle):
    scope = "token_confirm"
