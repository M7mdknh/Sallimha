"""Demo records in a real installation (production starts with no demo data; docs/PRODUCTION_SETUP.md).

`seed_demo` refuses outside local/test, so demo data reaches a staging or production database only by mistake, for
example by restoring a local dump. Detection is precise: the demo organisation's exact name, and accounts that still
accept a published demo password or the published demo second factor. A real person who signs in as "admin" with
their own password is not demo data.

Nothing is deleted. The audit trail is append-only and operational records protect each other, so removing a demo
organisation would mean rewriting history; the clean path is a fresh database (PRODUCTION_SETUP.md). What can be done
at once, and is reversible only by the controlled admin procedure, is to stop every demo sign-in."""

from dataclasses import dataclass

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from core.audit import audit
from core.crypto import decrypt_text
from ops.management.commands.seed_demo import DEMO_ORG_NAME, DEMO_PASSWORDS, DEMO_TOTP_SECRETS
from ops.models import Organization, Staff

__all__ = ["DEMO_ORG_NAME", "DemoFindings", "disable_demo_sign_ins", "find_demo_records"]


@dataclass(frozen=True)
class DemoFindings:
    orgs: list[int]  # organisations with the demo's exact name
    accounts: list[int]  # staff whose sign-in still works with a published demo password or second factor

    @property
    def any(self) -> bool:
        return bool(self.orgs or self.accounts)


def _demo_factor(staff) -> bool:
    secret = DEMO_TOTP_SECRETS.get(staff.user.username if staff.user_id else "")
    if not (secret and staff.mfa_secret_enc):
        return False
    try:
        return decrypt_text(staff.mfa_secret_enc) == secret
    except Exception:  # noqa: BLE001 - a secret that cannot be read is not the demo's
        return False


def find_demo_records() -> DemoFindings:
    """Read-only: `hashers.check_password` never re-hashes or saves, unlike `User.check_password`."""
    orgs = sorted(Organization.objects.filter(name=DEMO_ORG_NAME).values_list("id", flat=True))
    accounts = []
    users = get_user_model().objects.filter(username__in=list(DEMO_PASSWORDS))
    for staff in Staff.objects.filter(user__in=users).select_related("user"):
        if check_password(DEMO_PASSWORDS[staff.user.username], staff.user.password) or _demo_factor(staff):
            accounts.append(staff.id)
    return DemoFindings(orgs=orgs, accounts=sorted(accounts))


def disable_demo_sign_ins(operator: str, now=None) -> list[int]:
    """Stops every demo sign-in found: no usable password, no second factor, deactivated, every session ended."""
    now = now or timezone.now()
    disabled = []
    with transaction.atomic():
        for staff_id in find_demo_records().accounts:
            staff = Staff.objects.select_for_update(no_key=True, of=("self",)).select_related("user").get(pk=staff_id)
            staff.user.set_unusable_password()
            staff.user.save(update_fields=["password"])
            Staff.objects.filter(pk=staff.pk).update(enabled=False, deactivated_at=staff.deactivated_at or now,
                                                     mfa_secret_enc="", mfa_enrolled_at=None,
                                                     session_epoch=F("session_epoch") + 1)
            audit("demo.sign_in_disabled", actor_id=None, actor_label=f"server-operator:{operator[:60]}",
                  channel="system", entity_type="staff", entity_id=staff.id, summary={"operator": operator[:60]})
            disabled.append(staff.id)
    return disabled
