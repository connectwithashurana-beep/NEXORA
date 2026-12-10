from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.accounts.models import User


class Command(BaseCommand):
    help = "Mark a user's email as verified and the account active."

    def add_arguments(self, parser):
        parser.add_argument("email")

    def handle(self, *args, **opts):
        user = User.objects.filter(email__iexact=opts["email"].strip()).first()
        if not user:
            raise CommandError("No such user.")
        user.is_email_verified = True
        user.is_active = True
        user.email_verified_at = timezone.now()
        user.save(update_fields=["is_email_verified", "is_active", "email_verified_at"])
        self.stdout.write(f"Verified {user.email}")
