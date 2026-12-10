"""Independent SMTP / verification diagnostics for operators (no dummy email system)."""
from django.conf import settings
from django.core import signing
from django.core.mail import get_connection, send_mail
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.services.verification import SALT, make_verification_token

SMTP_BACKEND = "django.core.mail.backends.smtp.EmailBackend"


class Command(BaseCommand):
    help = "Test the SMTP connection, actual delivery, and verification token generation."

    def add_arguments(self, parser):
        parser.add_argument("--to", help="Test recipient (default: EMAIL_HOST_USER).")
        parser.add_argument(
            "--email",
            help="Existing account email: prints its verification link and validates its token "
                 "(read-only; does not activate the account).",
        )

    def handle(self, *args, **options):
        if settings.EMAIL_BACKEND != SMTP_BACKEND:
            raise CommandError(
                "EMAIL_BACKEND is not the SMTP backend. Set it to "
                f"{SMTP_BACKEND} in the backend environment to test real delivery."
            )
        self.stdout.write(f"SMTP host: {settings.EMAIL_HOST}:{settings.EMAIL_PORT}")
        self.stdout.write(f"TLS={settings.EMAIL_USE_TLS} SSL={settings.EMAIL_USE_SSL}")
        self.stdout.write(f"User: {settings.EMAIL_HOST_USER}  From: {settings.DEFAULT_FROM_EMAIL}")

        # 1. SMTP connection (never print the password).
        connection = get_connection(fail_silently=False)
        try:
            connection.open()
            self.stdout.write(self.style.SUCCESS("SMTP connection: OK"))
        except Exception as exc:
            raise CommandError(f"SMTP connection FAILED ({type(exc).__name__}): {exc}") from exc
        finally:
            try:
                connection.close()
            except Exception:
                pass

        # 2. Actual delivery. fail_silently=False is mandatory here.
        recipient = options["to"] or settings.EMAIL_HOST_USER
        try:
            sent = send_mail(
                "[NEXORA] SMTP test",
                "If you receive this, NEXORA's SMTP configuration is working.\n",
                settings.DEFAULT_FROM_EMAIL,
                [recipient],
                fail_silently=False,
            )
        except Exception as exc:
            raise CommandError(f"Test email FAILED ({type(exc).__name__}): {exc}") from exc
        if not sent:
            raise CommandError("Test email was not accepted by the mail backend.")
        self.stdout.write(self.style.SUCCESS(f"Test email delivered to {recipient}"))

        # 3/4. Verification URL + token validation (read-only).
        if options["email"]:
            from apps.accounts.models import User

            user = User.objects.filter(email__iexact=options["email"].strip()).first()
            if user is None:
                raise CommandError(f"No account found for {options['email']}")
            token = make_verification_token(user)
            link = f"{settings.FRONTEND_URL}/verify-email?token={token}"
            try:
                data = signing.loads(token, salt=SALT, max_age=settings.EMAIL_VERIFICATION_MAX_AGE)
            except signing.BadSignature as exc:
                raise CommandError(f"Generated token is invalid: {exc}") from exc
            self.stdout.write(f"Verification URL: {link}")
            self.stdout.write(
                self.style.SUCCESS(
                    f"Token valid (uid={data.get('uid')}, email={data.get('email')}, "
                    f"max_age={settings.EMAIL_VERIFICATION_MAX_AGE}s)"
                )
            )
            self.stdout.write(
                "Use the Resend verification button (or the resend-verification API) to "
                "deliver a fresh link to this address."
            )
