"""People directory, role grants and passwords (docs/02 matrix, ADR-0011, ADR-0018). Deactivate, never delete.

Three roles. A controlled team (ADR-0018): an admin adds each person with a password, gives it to them in person, and
is the only one who changes it later. Sign-in is the mobile number and that password; there is no second factor and no
first-sign-in code. A new password ends every session of that person."""

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import (
    CommonPasswordValidator,
    MinimumLengthValidator,
    UserAttributeSimilarityValidator,
    validate_password,
)
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from core.audit import audit
from core.crypto import keyed_hash
from core.errors import DomainError
from core.phone import PhoneInvalid, parse_phone
from ops.models import LIVE_TASK_STATUSES, EventAssignment, Role, Shift, Staff, Task
from ops.permissions import actor_label, can_access_event, has_role
from ops.services.alerts import raise_alert

VALET_MIN_PASSWORD = 8  # supervisors and admins keep the project-wide minimum (settings.AUTH_PASSWORD_VALIDATORS)


def _audit(action, actor, staff, **summary):
    audit(action, actor_id=actor.id if actor else None, actor_label=actor_label(actor) if actor else "anonymous",
          channel="console", entity_type="staff", entity_id=staff.id, summary=summary)


def can_grant(actor, role: str) -> bool:
    return bool(has_role(actor, Role.ADMIN) and role in Role.values)


def _may_manage(actor, target) -> bool:
    return bool(has_role(actor, Role.ADMIN) and actor.org_id == target.org_id and actor.id != target.id)


def _other_admins(staff) -> bool:
    return Staff.objects.filter(org_id=staff.org_id, role=Role.ADMIN, enabled=True).exclude(pk=staff.pk).exists()


def _ensure_user(staff, username: str | None = None):
    """Everyone signs in with their own account; the mobile number is the default sign-in name."""
    if staff.user_id:
        return staff.user
    user = get_user_model()(username=(username or staff.phone_e164).strip()[:150])
    user.set_unusable_password()  # usable once an admin sets the password
    user.save()
    staff.user = user
    staff.save(update_fields=["user"])
    return user


def create_staff(actor, full_name: str, phone: str, role: str, *, password: str | None = None,
                 username: str | None = None, event=None) -> Staff:
    """Adds a person; with `password` they can sign in at once (ADR-0018). `event` also puts them on that operation's
    team. `password=None` only for the server's bootstrap, which sets it with `manage.py changepassword`."""
    if role not in Role.values or not can_grant(actor, role):
        raise DomainError("forbidden")
    if not full_name.strip():
        raise DomainError("name_required")
    from ops.services.bootstrap import SIGN_IN_NAME

    if username and not SIGN_IN_NAME.fullmatch(username.strip()):
        raise DomainError("invalid_input")  # a number-shaped name could never be typed back (sign-in normalises it)
    try:
        parsed = parse_phone(phone)
    except PhoneInvalid as exc:
        raise DomainError("phone_invalid") from exc
    if event is not None and event.org_id != actor.org_id:
        raise DomainError("forbidden")
    try:
        with transaction.atomic():
            staff = Staff.objects.create(org_id=actor.org_id, full_name=full_name.strip()[:120],
                                         phone_e164=parsed.e164, phone_hash=keyed_hash(parsed.e164, "phone"),
                                         role=role)
            user = _ensure_user(staff, username)
            if password is not None:
                _apply_password(staff, user, password)
            if event is not None:
                EventAssignment.objects.create(event=event, staff=staff, assigned_by=actor)
            _audit("staff.create", actor, staff, role=role, event_id=event.id if event is not None else None)
    except IntegrityError as exc:
        raise DomainError("duplicate") from exc
    return staff


def _password_rules(staff):
    if staff.role != Role.VALET:
        return None  # project-wide validators
    return [UserAttributeSimilarityValidator(), MinimumLengthValidator(VALET_MIN_PASSWORD), CommonPasswordValidator()]


def normalize_identifier(identifier: str) -> str:
    """A sign-in name is a mobile number (however it is typed) or a username chosen before ADR-0011."""
    identifier = (identifier or "").strip()
    try:
        return parse_phone(identifier).e164
    except PhoneInvalid:
        return identifier


def _apply_password(staff, user, password: str) -> None:
    try:
        validate_password(password, user, password_validators=_password_rules(staff))
    except ValidationError as exc:
        raise DomainError("weak_password") from exc
    user.set_password(password)
    user.save(update_fields=["password"])


def set_password(actor, staff, password: str) -> Staff:
    """An admin sets anyone's password in their organisation, their own included (ADR-0018). Every session of that
    person ends; the caller keeps an admin's own session (console.views_admin). The password is never recorded."""
    if not (has_role(actor, Role.ADMIN) and actor.org_id == staff.org_id):
        raise DomainError("forbidden")
    with transaction.atomic():
        staff = Staff.objects.select_for_update(no_key=True).get(pk=staff.pk)
        if not staff.enabled:
            raise DomainError("staff_disabled")
        try:
            with transaction.atomic():
                user = _ensure_user(staff)
        except IntegrityError as exc:
            raise DomainError("duplicate") from exc
        _apply_password(staff, user, password)
        Staff.objects.filter(pk=staff.pk).update(session_epoch=F("session_epoch") + 1)
        _audit("staff.password_set", actor, staff)
    staff.refresh_from_db()
    return staff


def change_role(actor, staff, role: str, password: str | None = None) -> Staff:
    """A valet who becomes a supervisor or admin needs a new password that meets the stronger rule (12+), given by the
    admin with the change (ADR-0018); otherwise an 8-character valet password would guard an admin account."""
    if role not in Role.values or not _may_manage(actor, staff) or not can_grant(actor, role):
        raise DomainError("forbidden")
    with transaction.atomic():
        staff = Staff.objects.select_for_update(no_key=True).get(pk=staff.pk)
        if staff.role == Role.ADMIN and role != Role.ADMIN and not _other_admins(staff):
            raise DomainError("last_admin")
        if role != Role.VALET and Task.objects.filter(assignee=staff, status__in=LIVE_TASK_STATUSES).exists():
            raise DomainError("custody_open")  # finish or transfer their car before they stop being a valet
        before = staff.role
        staff.role = role
        if before == Role.VALET and role != Role.VALET:
            if not password:
                raise DomainError("password_required")
            try:
                with transaction.atomic():
                    user = _ensure_user(staff)
            except IntegrityError as exc:
                raise DomainError("duplicate") from exc
            _apply_password(staff, user, password)  # validated against the new role's rule
        staff.session_epoch += 1  # every existing session must sign in again with the new privileges
        staff.save(update_fields=["role", "session_epoch"])
        _audit("staff.role", actor, staff, before=before, after=role)
    return staff


def deactivate(actor, staff, reason: str) -> Staff:
    """Blocks new access immediately; open custody becomes a supervisor exception, never a silent release."""
    if not reason.strip():
        raise DomainError("reason_required")
    if not _may_manage(actor, staff):
        raise DomainError("forbidden")
    with transaction.atomic():
        staff = Staff.objects.select_for_update(no_key=True).get(pk=staff.pk)
        if staff.role == Role.ADMIN and not _other_admins(staff):
            raise DomainError("last_admin")
        now = timezone.now()
        staff.enabled = False
        staff.deactivated_at = now
        staff.session_epoch += 1
        staff.save(update_fields=["enabled", "deactivated_at", "session_epoch"])
        if staff.user_id:
            get_user_model().objects.filter(pk=staff.user_id).update(is_active=False)
        for task in Task.objects.filter(assignee=staff, status__in=LIVE_TASK_STATUSES).select_related("event"):
            raise_alert(task.event, "custody_exception", ticket=task.ticket, severity="critical",
                        dedupe_key=f"custody_exception:{task.id}:deactivated",
                        detail={"reason": "staff_deactivated", "staff_id": staff.id})
        _audit("staff.deactivate", actor, staff, reason=reason.strip()[:200])
    return staff


def reactivate(actor, staff) -> Staff:
    if not _may_manage(actor, staff):
        raise DomainError("forbidden")
    Staff.objects.filter(pk=staff.pk).update(enabled=True, deactivated_at=None)
    if staff.user_id:
        get_user_model().objects.filter(pk=staff.user_id).update(is_active=True)
    _audit("staff.reactivate", actor, staff)
    staff.refresh_from_db()
    return staff


def set_assignment(actor, staff, event, assigned: bool) -> None:
    """Puts a person on an operation's team or takes them off it (admins). Supervisors gain or lose that operation's
    scope with it; nobody is removed while their shift there is open."""
    if not _may_manage(actor, staff) or event.org_id != actor.org_id:
        raise DomainError("forbidden")
    with transaction.atomic():
        if assigned:
            if not staff.enabled:
                raise DomainError("staff_disabled")
            EventAssignment.objects.get_or_create(event=event, staff=staff, defaults={"assigned_by": actor})
        else:
            if Shift.objects.filter(event=event, staff=staff, ended_at__isnull=True).exists():
                raise DomainError("shift_open")
            EventAssignment.objects.filter(event=event, staff=staff).delete()
        _audit("staff.assignment", actor, staff, event_id=event.id, assigned=bool(assigned))


def set_project_member(actor, event, staff, member: bool) -> None:
    """The project page's team card (ADR-0025): an admin, or a supervisor on this project, puts a valet or supervisor
    on its team or takes them off. Nobody is taken off while their shift there is open; a supervisor never takes
    themselves off (they would lose the project). Archived or closed projects are not changed here."""
    if not has_role(actor, Role.SUPERVISOR) or not can_access_event(actor, event):
        raise DomainError("forbidden")
    if staff.org_id != event.org_id or staff.role not in (Role.VALET, Role.SUPERVISOR):
        raise DomainError("forbidden")
    if not member and staff.id == actor.id:
        raise DomainError("forbidden")
    if event.archived_at is not None:
        raise DomainError("archived")
    if event.status != event.Status.OPEN:
        raise DomainError("event_closed")
    with transaction.atomic():
        if member:
            if not staff.enabled:
                raise DomainError("staff_disabled")
            EventAssignment.objects.get_or_create(event=event, staff=staff, defaults={"assigned_by": actor})
        else:
            if Shift.objects.filter(event=event, staff=staff, ended_at__isnull=True).exists():
                raise DomainError("shift_open")
            EventAssignment.objects.filter(event=event, staff=staff).delete()
        _audit("staff.assignment", actor, staff, event_id=event.id, assigned=bool(member), from_project=True)
