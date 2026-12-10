from django.contrib import admin, messages
from django.db import transaction
from django.template.response import TemplateResponse
from django.utils import timezone

from apps.audit.actions import Action
from apps.audit.services import log_event

from .models import User
from .rbac import Role


class VerificationStatusFilter(admin.SimpleListFilter):
    """Verified / Pending / Rejected, using the existing verification + active flags."""

    title = "verification status"
    parameter_name = "verification_status"

    def lookups(self, request, model_admin):
        return (
            ("verified", "Verified"),
            ("pending", "Pending"),
            ("rejected", "Rejected"),
        )

    def queryset(self, request, queryset):
        value = self.value()
        if value == "verified":
            return queryset.filter(is_email_verified=True)
        if value == "pending":
            return queryset.filter(is_email_verified=False, is_active=True)
        if value == "rejected":
            return queryset.filter(is_active=False)
        return queryset


def _super_admin(request):
    """Only authenticated Super Admins (the only staff) may manage verification."""
    user = request.user
    return bool(
        user and user.is_authenticated and user.is_staff
        and getattr(user, "role", None) == Role.SUPER_ADMIN
    )


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    """
    Operator view only. Password/role/company/admin flags stay read-only; Super Admins can
    manage `is_email_verified` here, or in bulk via the verification actions.
    """

    list_display = ("email", "role", "company", "is_active", "is_email_verified", "email_verified_at", "last_login")
    list_filter = ("role", "is_active", "is_email_verified", VerificationStatusFilter)
    search_fields = ("email", "first_name", "last_name")
    actions = ("verify_selected_users", "reject_selected_users")

    def get_readonly_fields(self, request, obj=None):
        # Every field is read-only except the one flag a Super Admin is allowed to manage.
        fields = [f.name for f in User._meta.fields]
        if _super_admin(request):
            fields.remove("is_email_verified")
        return fields

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return _super_admin(request)

    def get_actions(self, request):
        actions = super().get_actions(request)
        if not _super_admin(request):  # normal company users / HR managers never see these
            actions.pop("verify_selected_users", None)
            actions.pop("reject_selected_users", None)
        return actions

    def _confirmation(self, request, queryset, action, question):
        """Explicit confirmation step (Django executes custom actions immediately otherwise)."""
        return TemplateResponse(
            request,
            "admin/accounts/user/verification_confirmation.html",
            {
                "title": question,
                "question": question,
                "action": action,
                "ids": [str(pk) for pk in queryset.values_list("pk", flat=True)],
                "users": list(queryset),
                "opts": self.model._meta,
            },
        )

    def save_model(self, request, obj, form, change):
        before = User.objects.filter(pk=obj.pk).values_list("is_email_verified", flat=True).first() if obj.pk else False
        becoming_verified = bool(obj.is_email_verified) and not before
        becoming_unverified = before and not obj.is_email_verified
        if becoming_verified:
            obj.email_verified_at = timezone.now()
        elif becoming_unverified:
            obj.email_verified_at = None
        super().save_model(request, obj, form, change)
        if becoming_verified or becoming_unverified:
            log_event(
                action=Action.EMAIL_VERIFIED if becoming_verified else Action.EMAIL_UNVERIFIED,
                actor=request.user,
                target=obj,
                metadata={"method": "admin-change-page"},
                request=request,
            )

    @admin.action(description="Verify Selected Users")
    def verify_selected_users(self, request, queryset):
        if not _super_admin(request):
            self.message_user(request, "Only Super Admins can verify users.", messages.ERROR)
            return
        question = "Verify the selected user(s)? Their email will be marked as verified."
        if request.POST.get("confirm") != "yes":
            return self._confirmation(request, queryset, "verify_selected_users", question)
        now = timezone.now()
        verified, skipped = [], 0
        with transaction.atomic():
            for user in queryset.select_for_update():
                if user.is_email_verified:
                    skipped += 1
                    continue
                user.is_email_verified = True
                user.email_verified_at = now
                user.save(update_fields=["is_email_verified", "email_verified_at", "updated_at"])
                log_event(
                    action=Action.EMAIL_VERIFIED,
                    actor=request.user, target=user,
                    metadata={"method": "admin-action"}, request=request,
                )
                verified.append(user.email)
        if verified:
            self.message_user(
                request, f"Verified {len(verified)} user(s): {', '.join(verified)}.", messages.SUCCESS
            )
        if skipped:
            self.message_user(request, f"{skipped} selected user(s) were already verified.", messages.INFO)

    @admin.action(description="Reject Selected Users")
    def reject_selected_users(self, request, queryset):
        if not _super_admin(request):
            self.message_user(request, "Only Super Admins can reject users.", messages.ERROR)
            return
        question = "Reject the selected user(s)? Their accounts will be deactivated and sessions revoked."
        if request.POST.get("confirm") != "yes":
            return self._confirmation(request, queryset, "reject_selected_users", question)
        rejected = []
        with transaction.atomic():
            for user in queryset.select_for_update():
                user.is_active = False  # verification state is preserved; sessions are killed
                user.revoke_all_sessions()
                user.save(update_fields=["is_active", "token_version", "updated_at"])
                log_event(
                    action=Action.USER_DEACTIVATED,
                    actor=request.user, target=user,
                    metadata={"method": "admin-action", "reason": "rejected"}, request=request,
                )
                rejected.append(user.email)
        self.message_user(
            request, f"Rejected {len(rejected)} user(s): {', '.join(rejected)}.", messages.SUCCESS
        )
