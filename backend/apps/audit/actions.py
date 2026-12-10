"""Canonical audit action names."""


class Action:
    COMPANY_REGISTERED = "company.registered"
    COMPANY_UPDATED = "company.updated"
    COMPANY_SUSPENDED = "company.suspended"
    COMPANY_ACTIVATED = "company.activated"

    LOGIN_SUCCESS = "auth.login.success"
    LOGIN_FAILED = "auth.login.failed"
    LOGOUT = "auth.logout"
    LOGOUT_ALL = "auth.logout_all"
    EMAIL_VERIFIED = "auth.email.verified"
    EMAIL_UNVERIFIED = "auth.email.unverified"
    PASSWORD_CHANGED = "auth.password.changed"
    PASSWORD_RESET_REQUESTED = "auth.password.reset_requested"
    PASSWORD_RESET_COMPLETED = "auth.password.reset_completed"

    USER_CREATED = "user.created"
    USER_UPDATED = "user.updated"
    USER_ROLE_CHANGED = "user.role_changed"
    USER_DEACTIVATED = "user.deactivated"
    USER_ACTIVATED = "user.activated"
    USER_INVITATION_RESENT = "user.invitation_resent"
    PROFILE_UPDATED = "profile.updated"
