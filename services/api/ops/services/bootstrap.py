"""The first set-up of a real installation (docs/PRODUCTION_SETUP.md): one organisation, its venue, the key board,
optional parking zones and the first admin, in one transaction. Production starts with no demo data, and nothing in
the app can create an organisation, a venue or a key board, so this is the only way in.

It creates no credential. The admin's account cannot be used until the controlled procedure gives them a setup code
and a second factor (`manage.py admin_access <phone> --first-admin`, ADR-0012), in an interactive terminal."""

import re
from dataclasses import dataclass, field
from zoneinfo import available_timezones

from django.contrib.auth import get_user_model
from django.db import IntegrityError, connection, transaction

from core.audit import audit
from core.crypto import keyed_hash
from core.errors import DomainError
from core.phone import PhoneInvalid, parse_phone
from ops.models import KeyStation, Organization, ParkingZone, Role, Staff, Venue
from ops.services.staffdir import _ensure_user

ZONE_CODE = re.compile(r"[A-Z0-9]{1,6}")  # the same rule as adding a zone in Settings (ADR-0015)
# Starts with a letter, so it can never be read as a phone number: sign-in turns anything number-like into +966…
# before looking it up, so a number-shaped name would never match (B12-03).
SIGN_IN_NAME = re.compile(r"[A-Za-z][A-Za-z0-9._-]{2,149}")
MAX_HOOKS = 5000
_BOOTSTRAP_LOCK = (4244, 0)  # advisory lock namespace: 4242 events, 4243 webhook inbox


@dataclass(frozen=True)
class SitePlan:
    org: str
    venue: str
    timezone: str
    hooks: int
    admin_name: str
    admin_phone: str  # E.164
    operator: str
    admin_username: str = ""
    key_board: str = "Key board"
    pickup_ar: str = ""
    pickup_en: str = ""
    zones: tuple[tuple[str, str, str], ...] = field(default=())  # (code, label_ar, label_en)


def _text(value: str | None, what: str, limit: int) -> str:
    value = (value or "").strip()
    if not value:
        raise DomainError("invalid_input", detail=f"{what} is required")
    if len(value) > limit:
        raise DomainError("invalid_input", detail=f"{what} is longer than {limit} characters")
    return value


def parse_zone(spec: str) -> tuple[str, str, str]:
    """`CODE:Arabic label:English label`, e.g. `A:المنطقة أ:Zone A`."""
    parts = [p.strip() for p in spec.split(":", 2)]
    if len(parts) != 3 or not (parts[1] and parts[2]):
        raise DomainError("invalid_input", detail=f"zone {spec!r}: use CODE:Arabic label:English label")
    code = parts[0].upper()
    if not ZONE_CODE.fullmatch(code):
        raise DomainError("invalid_input", detail=f"zone {spec!r}: the code is 1-6 Latin letters or digits")
    if len(parts[1]) > 80 or len(parts[2]) > 80:
        raise DomainError("invalid_input", detail=f"zone {spec!r}: labels are at most 80 characters")
    return code, parts[1], parts[2]


def make_plan(*, org, venue, timezone, hooks, admin_name, admin_phone, operator, admin_username=None,
              key_board=None, pickup_ar=None, pickup_en=None, zones=()) -> SitePlan:
    """Checks every input before anything is written; refusals name the input."""
    if timezone not in available_timezones():
        raise DomainError("invalid_input", detail=f"time zone {timezone!r} is not an IANA name such as Asia/Riyadh")
    if not isinstance(hooks, int) or not 1 <= hooks <= MAX_HOOKS:
        raise DomainError("invalid_input", detail=f"hooks must be a whole number from 1 to {MAX_HOOKS}")
    try:
        phone = parse_phone(admin_phone or "").e164
    except PhoneInvalid as exc:
        raise DomainError("invalid_input", detail="admin phone is not a valid mobile number") from exc
    parsed = tuple(parse_zone(z) for z in zones)
    username = (admin_username or "").strip()
    if username and not SIGN_IN_NAME.fullmatch(username):
        raise DomainError("invalid_input", detail=(
            "admin username: 3-150 Latin letters, digits, dot, dash or underscore, starting with a letter; leave it "
            "out to sign in with the mobile number"))
    codes = [code for code, _ar, _en in parsed]
    if len(set(codes)) != len(codes):
        raise DomainError("invalid_input", detail="zone codes must be unique")
    return SitePlan(org=_text(org, "org", 120), venue=_text(venue, "venue", 120), timezone=timezone, hooks=hooks,
                    admin_name=_text(admin_name, "admin name", 120), admin_phone=phone,
                    operator=_text(operator, "operator", 60),
                    admin_username=username,
                    key_board=_text(key_board or "Key board", "key board", 80),
                    pickup_ar=(pickup_ar or "").strip()[:120], pickup_en=(pickup_en or "").strip()[:120],
                    zones=parsed)


def bootstrap_site(plan: SitePlan) -> Staff:
    """Creates the site from a checked plan. Refused once any organisation exists: a second run never adds a second
    organisation or a second unapproved admin."""
    with transaction.atomic():
        # Serialise concurrent runs (an empty table has no row to lock): the first one wins, the other then sees
        # the organisation and is refused.
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(%s, %s)", _BOOTSTRAP_LOCK)
        if Organization.objects.exists():
            raise DomainError("already_set_up")
        sign_in = plan.admin_username or plan.admin_phone
        if get_user_model().objects.filter(username__iexact=sign_in).exists():
            raise DomainError("invalid_input", detail=f"the sign-in name {sign_in!r} is already taken")
        org = Organization.objects.create(name=plan.org)
        venue_fields = {"pickup_point_ar": plan.pickup_ar} if plan.pickup_ar else {}
        if plan.pickup_en:
            venue_fields["pickup_point_en"] = plan.pickup_en
        venue = Venue.objects.create(org=org, name=plan.venue, timezone=plan.timezone, **venue_fields)
        KeyStation.objects.create(venue=venue, name=plan.key_board, hook_count=plan.hooks)
        for code, label_ar, label_en in plan.zones:
            ParkingZone.objects.create(venue=venue, code=code, label_ar=label_ar, label_en=label_en)
        admin = Staff.objects.create(org=org, full_name=plan.admin_name, phone_e164=plan.admin_phone,
                                     phone_hash=keyed_hash(plan.admin_phone, "phone"), role=Role.ADMIN)
        try:
            with transaction.atomic():
                _ensure_user(admin, plan.admin_username or None)  # unusable password until admin_access
        except IntegrityError as exc:  # a concurrent sign-up took the name between the check and here
            raise DomainError("invalid_input", detail=f"the sign-in name {sign_in!r} is already taken") from exc
        audit("site.bootstrap", actor_id=None, actor_label=f"server-operator:{plan.operator}", channel="system",
              entity_type="organization", entity_id=org.id,
              summary={"operator": plan.operator, "venue_id": venue.id, "admin_staff_id": admin.id,
                       "hooks": plan.hooks, "zones": [code for code, _ar, _en in plan.zones]})
    return admin
