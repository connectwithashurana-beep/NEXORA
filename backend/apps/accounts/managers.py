from django.contrib.auth.base_user import BaseUserManager

from .rbac import Role


class UserManager(BaseUserManager):
    use_in_migrations = True

    @staticmethod
    def normalize_email_address(email):
        return (email or "").strip().lower()

    def _build(self, email, password, **extra):
        email = self.normalize_email_address(email)
        if not email:
            raise ValueError("An email address is required.")
        user = self.model(email=email, **extra)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        return user

    def create_user(self, email, password=None, **extra):
        """Tenant user. Requires a company and can never be a Super Admin."""
        extra.setdefault("role", Role.EMPLOYEE)
        if extra["role"] == Role.SUPER_ADMIN:
            raise ValueError("Super Admins must be created with create_superuser().")
        if not (extra.get("company") or extra.get("company_id")):
            raise ValueError("Tenant users must belong to a company.")
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        user = self._build(email, password, **extra)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra):
        """Platform operator. Only reachable from the CLI (manage.py createsuperuser)."""
        extra.update(
            role=Role.SUPER_ADMIN, company=None, is_staff=True, is_superuser=True,
            is_email_verified=True,
        )
        if not password:
            raise ValueError("Super Admins require a password.")
        user = self._build(email, password, **extra)
        user.save(using=self._db)
        return user
