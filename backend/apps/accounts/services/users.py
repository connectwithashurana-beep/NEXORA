from django.db import IntegrityError, transaction
from rest_framework import exceptions, serializers

from apps.accounts import emails
from apps.accounts.models import User
from apps.accounts.rbac import assignable_roles
from apps.audit.actions import Action
from apps.audit.services import diff, log_event

PROFILE_FIELDS = ("first_name", "last_name", "phone")


def assert_can_manage(actor, target):
    """
    Hierarchy guard used by every state-changing user operation:
      * same company (defence in depth - queryset scoping already guarantees it)
      * never yourself (use the profile / change-password endpoints)
      * only users strictly BELOW your own rank (so an Admin cannot touch the Owner or other Admins)
    """
    if actor.company_id is None or target.company_id != actor.company_id:
        raise exceptions.PermissionDenied("You cannot manage this user.")
    if actor.pk == target.pk:
        raise exceptions.PermissionDenied("You cannot perform this action on your own account.", code="self_action")
    if actor.rank <= target.rank:
        raise exceptions.PermissionDenied(
            "You cannot manage a user with an equal or higher role.", code="role_hierarchy"
        )


def _lock(target):
    return User.objects.select_for_update(of=("self",)).get(pk=target.pk)


def create_company_user(*, request, actor, email, first_name, last_name="", phone="", role):
    if role not in assignable_roles(actor.role):
        raise exceptions.PermissionDenied("You are not allowed to assign this role.", code="role_not_assignable")
    try:
        with transaction.atomic():
            user = User.objects.create_user(
                email=email, password=None, first_name=first_name, last_name=last_name,
                phone=phone, company=actor.company, role=role, created_by=actor,
            )
            log_event(
                action=Action.USER_CREATED, actor=actor, target=user,
                metadata={"role": role}, request=request,
            )
    except IntegrityError:
        raise serializers.ValidationError({"email": ["A user with this email already exists."]})
    emails.send_invitation_email(user, invited_by=actor)
    return user


def update_user_profile(*, request, actor, target, data):
    with transaction.atomic():
        target = _lock(target)
        assert_can_manage(actor, target)
        before = {f: getattr(target, f) for f in PROFILE_FIELDS}
        for field in PROFILE_FIELDS:
            if field in data:
                setattr(target, field, data[field])
        target.save(update_fields=[*PROFILE_FIELDS, "updated_at"])
        after = {f: getattr(target, f) for f in PROFILE_FIELDS}
        changes = diff(before, after, PROFILE_FIELDS)
        if changes:
            log_event(action=Action.USER_UPDATED, actor=actor, target=target, metadata={"changes": changes}, request=request)
    return target


def change_user_role(*, request, actor, target, new_role):
    with transaction.atomic():
        target = _lock(target)
        assert_can_manage(actor, target)
        if new_role not in assignable_roles(actor.role):
            raise exceptions.PermissionDenied("You are not allowed to assign this role.", code="role_not_assignable")
        old_role = target.role
        if new_role != old_role:
            target.role = new_role
            target.save(update_fields=["role", "updated_at"])
            log_event(
                action=Action.USER_ROLE_CHANGED, actor=actor, target=target,
                metadata={"from": old_role, "to": new_role}, request=request,
            )
    return target


def set_user_active(*, request, actor, target, active):
    with transaction.atomic():
        target = _lock(target)
        assert_can_manage(actor, target)
        if target.is_active != active:
            target.is_active = active
            fields = ["is_active", "updated_at"]
            if active:
                target.failed_login_attempts = 0
                target.locked_until = None
                fields += ["failed_login_attempts", "locked_until"]
            else:
                target.revoke_all_sessions()  # kill live sessions immediately
                fields.append("token_version")
            target.save(update_fields=fields)
            log_event(
                action=Action.USER_ACTIVATED if active else Action.USER_DEACTIVATED,
                actor=actor, target=target, request=request,
            )
    return target


def resend_invitation(*, request, actor, target):
    with transaction.atomic():
        target = _lock(target)
        assert_can_manage(actor, target)
        if target.has_usable_password():
            raise serializers.ValidationError({"detail": "This user has already accepted their invitation."})
        log_event(action=Action.USER_INVITATION_RESENT, actor=actor, target=target, request=request)
    emails.send_invitation_email(target, invited_by=actor)
    return target


def update_own_profile(*, request, user, data):
    with transaction.atomic():
        user = _lock(user)
        before = {f: getattr(user, f) for f in PROFILE_FIELDS}
        for field in PROFILE_FIELDS:
            if field in data:
                setattr(user, field, data[field])
        user.save(update_fields=[*PROFILE_FIELDS, "updated_at"])
        after = {f: getattr(user, f) for f in PROFILE_FIELDS}
        changes = diff(before, after, PROFILE_FIELDS)
        if changes:
            log_event(action=Action.PROFILE_UPDATED, actor=user, target=user, metadata={"changes": changes}, request=request)
    return user
