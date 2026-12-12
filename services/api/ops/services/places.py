"""Places and projects (ADR-0019). A place (Venue) holds the key board, the time zone and defaults; a project (Event)
follows its place for every value it has not changed. Timings and message texts resolve company ← place ← project per
key; the pickup point place ← project. Zones belong to the place, plus a project's own extra zones, minus the place
zones that project hides. Admins only, within their organisation; every change is audited."""

import re
from zoneinfo import available_timezones

from django.db import IntegrityError, transaction
from django.db.models import Q

from core.audit import audit
from core.errors import DomainError
from ops.models import Event, KeyOccupancy, KeyStation, ParkingZone, Role, Venue
from ops.permissions import actor_label, has_role
from ops.services import config

_ZONE_CODE = re.compile(r"[A-Z0-9]{1,6}")


def _admin_of(actor, org_id) -> None:
    if not (has_role(actor, Role.ADMIN) and actor.org_id == org_id):
        raise DomainError("forbidden")


def _audit(action, actor, entity_type, entity_id, event_id=None, **summary):
    audit(action, actor_id=actor.id, actor_label=actor_label(actor), channel="console", entity_type=entity_type,
          entity_id=entity_id, event_id=event_id, summary=summary)


# --- resolution ------------------------------------------------------------------------------------------------------

def place_timings(venue) -> dict:
    return {**config.current_timings(venue.org), **(venue.timings or {})}


def project_timings(event) -> dict:
    return {**place_timings(event.venue), **(event.timings or {})}


def template_overrides(event) -> dict:
    """Message texts for this project's customers: company ← place ← project, per message."""
    return {**config.template_overrides(event.org), **(event.venue.template_overrides or {}),
            **(event.template_overrides or {})}


def pickup_point(event, language: str) -> str:
    venue = event.venue
    if language == "ar":
        return event.pickup_point_ar or venue.pickup_point_ar
    return event.pickup_point_en or venue.pickup_point_en


def zones_for(event):
    """The zones a valet may park in for this project: the place's active zones it does not hide, and its own."""
    hidden = event.hidden_zones.values("id")
    place = Q(venue_id=event.venue_id, event__isnull=True) & ~Q(id__in=hidden)
    return ParkingZone.objects.filter(place | Q(event=event), active=True).order_by("code")


def zone_for(event, code: str):
    return zones_for(event).filter(code__iexact=(code or "").strip()).first()


# --- timings and texts -----------------------------------------------------------------------------------------------

def _checked_timings(changes: dict) -> None:
    for key, value in changes.items():
        if value is None and key in config.TIMING_BOUNDS:
            continue  # reset: follow the parent again
        if key not in config.TIMING_BOUNDS or not isinstance(value, int) or isinstance(value, bool):
            raise DomainError("invalid_setting")
        low, high = config.TIMING_BOUNDS[key]
        if not low <= value <= high:
            raise DomainError("invalid_setting")


def _merge(current: dict, changes: dict) -> dict:
    merged = {**(current or {}), **changes}
    return {k: v for k, v in merged.items() if v is not None}


def _coherent(resolved: dict) -> None:
    if resolved["offer_window_s"] > resolved["hard_limit_s"]:
        raise DomainError("invalid_setting")


def set_place_timings(actor, venue, changes: dict) -> dict:
    _admin_of(actor, venue.org_id)
    _checked_timings(changes)
    with transaction.atomic():
        venue = Venue.objects.select_for_update().get(pk=venue.pk)
        before = dict(venue.timings or {})
        venue.timings = _merge(venue.timings, changes)
        _coherent(place_timings(venue))
        for event in venue.events.filter(status=Event.Status.OPEN):
            event.venue = venue
            _coherent(project_timings(event))  # a place change may not break an open project's own values
        venue.save(update_fields=["timings"])
        _audit("place.timings", actor, "venue", venue.id, before=before, after=venue.timings)
    return venue.timings


def set_project_timings(actor, event, changes: dict) -> dict:
    _admin_of(actor, event.org_id)
    _checked_timings(changes)
    with transaction.atomic():
        event = Event.objects.select_for_update(no_key=True).select_related("venue").get(pk=event.pk)
        before = dict(event.timings or {})
        event.timings = _merge(event.timings, changes)
        _coherent(project_timings(event))
        event.save(update_fields=["timings"])
        _audit("project.timings", actor, "event", event.id, event_id=event.id, before=before, after=event.timings)
    return event.timings


def set_place_templates(actor, venue, overrides: dict) -> dict:
    _admin_of(actor, venue.org_id)
    config.check_templates(overrides)
    with transaction.atomic():
        venue = Venue.objects.select_for_update().get(pk=venue.pk)
        venue.template_overrides = _merge(venue.template_overrides, overrides)
        venue.save(update_fields=["template_overrides"])
        _audit("place.templates", actor, "venue", venue.id, keys=sorted(overrides))
    return venue.template_overrides


def set_project_templates(actor, event, overrides: dict) -> dict:
    _admin_of(actor, event.org_id)
    config.check_templates(overrides)
    with transaction.atomic():
        event = Event.objects.select_for_update(no_key=True).get(pk=event.pk)
        event.template_overrides = _merge(event.template_overrides, overrides)
        event.save(update_fields=["template_overrides"])
        _audit("project.templates", actor, "event", event.id, event_id=event.id, keys=sorted(overrides))
    return event.template_overrides


def set_project_pickup(actor, event, pickup_ar: str, pickup_en: str) -> Event:
    """Empty values follow the place again."""
    _admin_of(actor, event.org_id)
    pickup_ar, pickup_en = (pickup_ar or "").strip()[:120], (pickup_en or "").strip()[:120]
    Event.objects.filter(pk=event.pk).update(pickup_point_ar=pickup_ar, pickup_point_en=pickup_en)
    _audit("project.pickup", actor, "event", event.id, event_id=event.id, ar=pickup_ar, en=pickup_en)
    event.refresh_from_db()
    return event


# --- places ----------------------------------------------------------------------------------------------------------

def maps_url(venue) -> str | None:
    """The place's Google Maps link for valets and supervisors (ADR-0024); None while its location is not set."""
    if venue.latitude is None or venue.longitude is None:
        return None
    return f"https://www.google.com/maps?q={float(venue.latitude)},{float(venue.longitude)}"


def _checked_location(location) -> tuple[float, float]:
    """A place's map location (lat, lng): where it is, the parking map opens and Open in Maps points."""
    try:
        lat, lng = float(location[0]), float(location[1])
    except (TypeError, ValueError, IndexError, KeyError):
        raise DomainError("invalid_input") from None
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        raise DomainError("invalid_input")
    return round(lat, 6), round(lng, 6)


def create_place(actor, name: str, time_zone: str, hooks: int, pickup_ar: str, pickup_en: str, *,
                 location=None) -> Venue:
    """`location` (lat, lng) is required from the console (the API refuses a place without one); only setup
    commands may leave it empty, to be set from Places later."""
    _admin_of(actor, actor.org_id)
    name = (name or "").strip()
    if not name or time_zone not in available_timezones() or not isinstance(hooks, int) or not 1 <= hooks <= 5000:
        raise DomainError("invalid_input")
    where = dict(zip(("latitude", "longitude"), _checked_location(location), strict=True)) if location else {}
    fields = {k: v.strip()[:120] for k, v in (("pickup_point_ar", pickup_ar), ("pickup_point_en", pickup_en))
              if (v or "").strip()}
    with transaction.atomic():
        venue = Venue.objects.create(org_id=actor.org_id, name=name[:120], timezone=time_zone, **fields, **where)
        KeyStation.objects.create(venue=venue, name="Key board", hook_count=hooks)
        _audit("place.create", actor, "venue", venue.id, name=venue.name, hooks=hooks)
    return venue


def update_place(actor, venue, *, name: str | None = None, pickup_point_ar: str | None = None,
                 pickup_point_en: str | None = None, hooks: int | None = None, location=None) -> Venue:
    """Hooks may be raised, or lowered only while no unreleased key hangs above the new count (ADR-0005 C1)."""
    _admin_of(actor, venue.org_id)
    with transaction.atomic():
        venue = Venue.objects.select_for_update().get(pk=venue.pk)
        changed = {}
        for field, value in (("name", name), ("pickup_point_ar", pickup_point_ar),
                             ("pickup_point_en", pickup_point_en)):
            if value is not None:
                if not value.strip():
                    raise DomainError("invalid_input")
                setattr(venue, field, value.strip()[:120])
                changed[field] = getattr(venue, field)
        if location is not None:
            venue.latitude, venue.longitude = _checked_location(location)
            changed["latitude"], changed["longitude"] = float(venue.latitude), float(venue.longitude)
        if changed:
            venue.save(update_fields=list(changed))
        if hooks is not None:
            if not isinstance(hooks, int) or not 1 <= hooks <= 5000:
                raise DomainError("invalid_input")
            station = KeyStation.objects.select_for_update().filter(venue=venue).order_by("id").first()
            if station is None:
                station = KeyStation.objects.create(venue=venue, name="Key board", hook_count=hooks)
            elif KeyOccupancy.objects.filter(key_station=station, released_at__isnull=True,
                                             hook_number__gt=hooks).exists():
                raise DomainError("hooks_in_use")
            else:
                station.hook_count = hooks
                station.save(update_fields=["hook_count"])
            changed["hooks"] = hooks
        _audit("place.update", actor, "venue", venue.id, **changed)
    return venue


# --- zones -----------------------------------------------------------------------------------------------------------

def add_zone(actor, venue, code: str, label_ar: str, label_en: str, *, project=None) -> ParkingZone:
    """A place zone, or with `project` an extra zone for that project only. A code never repeats a place zone's code
    at that place, nor another zone of the same project."""
    _admin_of(actor, venue.org_id)
    if project is not None and project.venue_id != venue.id:
        raise DomainError("forbidden")
    code = (code or "").strip().upper()
    label_ar, label_en = (label_ar or "").strip()[:80], (label_en or "").strip()[:80]
    if not _ZONE_CODE.fullmatch(code):
        raise DomainError("zone_code_invalid")
    if not (label_ar and label_en):
        raise DomainError("invalid_input")
    place_zone = ParkingZone.objects.filter(venue=venue, event__isnull=True, code__iexact=code)
    if project is None:
        clash = place_zone.exists() or ParkingZone.objects.filter(venue=venue, code__iexact=code).exists()
    else:
        # Projects at one place open at the same time share the key board and often staff: no shared extra code.
        clash = place_zone.exists() or ParkingZone.objects.filter(
            Q(event=project) | Q(venue=venue, event__status=Event.Status.OPEN), code__iexact=code).exists()
    if clash:
        raise DomainError("zone_exists")
    try:
        with transaction.atomic():
            zone = ParkingZone.objects.create(venue=venue, event=project, code=code, label_ar=label_ar,
                                              label_en=label_en)
    except IntegrityError as exc:
        raise DomainError("zone_exists") from exc
    # Place zones keep the action name ADR-0015 documented; a project's extra zone is its own action.
    _audit("project.zone_added" if project else "venue.zone_added", actor, "venue", venue.id,
           event_id=project.id if project else None, code=code, label_en=label_en)
    return zone


def update_zone(actor, zone, *, label_ar: str | None = None, label_en: str | None = None,
                active: bool | None = None) -> ParkingZone:
    """Rename or turn off/on; the code never changes and a zone is never deleted (cars parked there keep it)."""
    _admin_of(actor, zone.venue.org_id)
    fields = []
    for field, value in (("label_ar", label_ar), ("label_en", label_en)):
        if value is not None:
            if not value.strip():
                raise DomainError("invalid_input")
            setattr(zone, field, value.strip()[:80])
            fields.append(field)
    if active is not None:
        zone.active = bool(active)
        fields.append("active")
    if fields:
        zone.save(update_fields=fields)
    _audit("zone.update", actor, "venue", zone.venue_id, event_id=zone.event_id, code=zone.code,
           **{f: getattr(zone, f) for f in fields})
    return zone


def set_zone_hidden(actor, event, zone, hidden: bool) -> None:
    """Hide a place zone for one project: no new car is parked there in that project."""
    _admin_of(actor, event.org_id)
    if zone.venue_id != event.venue_id or zone.event_id is not None:
        raise DomainError("forbidden")  # only the project's own place zones; its extra zones are turned off instead
    if hidden:
        event.hidden_zones.add(zone)
    else:
        event.hidden_zones.remove(zone)
    _audit("project.zone_hidden", actor, "event", event.id, event_id=event.id, code=zone.code, hidden=bool(hidden))
