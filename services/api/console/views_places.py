"""Places and projects (ADR-0019): a place's defaults, zones and key board; a project's own changes over its place.
Admins only, within their organisation (the services check it again); other organisations' objects are 404."""

from zoneinfo import ZoneInfo

from django.db.models import Sum
from django.db.models.functions import Coalesce
from django.http import Http404
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework.views import APIView

from console import serializers as s
from console.common import IsConsoleStaff, actor_of, domain_response, idempotent_post, out, scoped_event, validated
from console.views import command_schema
from core.errors import DomainError
from ops.models import ParkingZone, Role, Venue
from ops.permissions import require
from ops.services import config, maplink, places, removal
from ops.services.localtime import parse_local_at

READ_REFUSALS = {403: s.ErrorResponse, 404: OpenApiResponse(description="Not found or out of scope")}


class Command(APIView):
    permission_classes = [IsConsoleStaff]


def _admin(request):
    actor = actor_of(request)
    require(actor, Role.ADMIN)
    return actor


def _place(actor, venue_id, *, writable: bool = True) -> Venue:
    """An archived place is read-only until restored (ADR-0024)."""
    venue = Venue.objects.filter(pk=venue_id, org_id=actor.org_id).first()
    if venue is None:
        raise Http404
    if writable and venue.archived_at is not None:
        raise DomainError("archived")
    return venue


def _project(actor, event_id, *, writable: bool = True):
    event = scoped_event(actor, event_id)
    require(actor, Role.ADMIN, event)
    if writable and event.archived_at is not None:
        raise DomainError("archived")
    return event


def place_rows(actor, *, archived: bool = False) -> list[dict]:
    """The places, archived ones only when asked for (ADR-0024)."""
    venues = Venue.objects.filter(org_id=actor.org_id)
    if not archived:
        venues = venues.filter(archived_at__isnull=True)
    venues = (venues.prefetch_related("zones").annotate(hooks=Coalesce(Sum("key_stations__hook_count"), 0))
              .order_by("name"))
    return [{"id": v.id, "name": v.name, "time_zone": v.timezone, "key_hooks": v.hooks,
             "pickup_point_ar": v.pickup_point_ar, "pickup_point_en": v.pickup_point_en,
             "timings": v.timings or {}, "template_overrides": v.template_overrides or {},
             "zones": [{"id": z.id, "code": z.code, "label_ar": z.label_ar, "label_en": z.label_en, "active": z.active}
                       for z in sorted(v.zones.all(), key=lambda z: z.code) if z.event_id is None],
             "centre": ({"lat": float(v.latitude), "lng": float(v.longitude)} if v.latitude is not None else None),
             "archived": v.archived_at is not None}
            for v in venues]


class Places(Command):
    @extend_schema(parameters=[OpenApiParameter("archived", bool, description="Include archived places")],
                   responses={200: s.VenueRow(many=True), **READ_REFUSALS})
    @domain_response
    def get(self, request):
        return out(s.VenueRow, place_rows(_admin(request), archived=request.query_params.get("archived") == "1"))

    @command_schema(s.CreatePlaceRequest, s.IdResponse)
    @idempotent_post
    @domain_response
    def post(self, request):
        actor = _admin(request)
        d = validated(s.CreatePlaceRequest, request.data)
        venue = places.create_place(actor, d["name"], d["time_zone"], d["hooks"], d["pickup_point_ar"],
                                    d["pickup_point_en"], location=(d["location"]["lat"], d["location"]["lng"]))
        return out(s.IdResponse, {"id": venue.id})


class Place(Command):
    @command_schema(s.UpdatePlaceRequest, s.IdResponse, operation_id="venues_update")
    @idempotent_post
    @domain_response
    def post(self, request, venue_id):
        actor = _admin(request)
        d = validated(s.UpdatePlaceRequest, request.data)
        if "location" in d:
            d["location"] = (d["location"]["lat"], d["location"]["lng"])
        venue = places.update_place(actor, _place(actor, venue_id), **d)
        return out(s.IdResponse, {"id": venue.id})


class PlaceZones(Command):
    """Add a zone to a place; every project there shows it unless it hides it."""

    @command_schema(s.ZoneRequest, s.IdResponse)
    @idempotent_post
    @domain_response
    def post(self, request, venue_id):
        actor = _admin(request)
        d = validated(s.ZoneRequest, request.data)
        zone = places.add_zone(actor, _place(actor, venue_id), d["code"], d["label_ar"], d["label_en"])
        return out(s.IdResponse, {"id": zone.id})


class Zone(Command):
    """Rename a zone or turn it off/on (a place zone, or a project's extra zone). Never deleted."""

    @command_schema(s.ZoneUpdateRequest, s.IdResponse)
    @idempotent_post
    @domain_response
    def post(self, request, zone_id):
        actor = _admin(request)
        zone = ParkingZone.objects.select_related("venue").filter(pk=zone_id, venue__org_id=actor.org_id).first()
        if zone is None:
            raise Http404
        return out(s.IdResponse, {"id": places.update_zone(actor, zone,
                                                           **validated(s.ZoneUpdateRequest, request.data)).id})


class PlaceTimings(Command):
    @command_schema(s.ScopedTimingsRequest, s.OkResponse)
    @idempotent_post
    @domain_response
    def post(self, request, venue_id):
        actor = _admin(request)
        places.set_place_timings(actor, _place(actor, venue_id), validated(s.ScopedTimingsRequest,
                                                                           request.data)["timings"])
        return out(s.OkResponse, {"ok": True})


class PlaceTemplates(Command):
    @command_schema(s.ScopedTemplatesRequest, s.OkResponse)
    @idempotent_post
    @domain_response
    def post(self, request, venue_id):
        actor = _admin(request)
        places.set_place_templates(actor, _place(actor, venue_id), validated(s.ScopedTemplatesRequest,
                                                                             request.data)["overrides"])
        return out(s.OkResponse, {"ok": True})


# --- a project's own changes -----------------------------------------------------------------------------------------

def project_settings(event) -> dict:
    venue = event.venue
    hidden = set(event.hidden_zones.values_list("id", flat=True))
    zones = ParkingZone.objects.filter(venue=venue, event__isnull=True) | ParkingZone.objects.filter(event=event)
    inherited = {**config.template_overrides(event.org), **(venue.template_overrides or {})}
    from django.db.models import Count

    from ops.models import Ticket

    parked = dict(Ticket.objects.filter(event=event, state__in=[Ticket.State.PARKED, Ticket.State.RETRIEVING,
                                                                 Ticket.State.READY], location_zone__isnull=False)
                  .values_list("location_zone").annotate(n=Count("id")).values_list("location_zone", "n"))
    return {
        "id": event.id, "name": event.name, "status": event.status, "venue_id": venue.id, "venue_name": venue.name,
        "starts_at_local": event.starts_at.astimezone(ZoneInfo(venue.timezone or "Asia/Riyadh"))
        .strftime("%Y-%m-%dT%H:%M"),
        "archived": event.archived_at is not None,
        "pickup_point_ar": event.pickup_point_ar, "pickup_point_en": event.pickup_point_en,
        "place_pickup_point_ar": venue.pickup_point_ar, "place_pickup_point_en": venue.pickup_point_en,
        "timings": event.timings or {}, "place_timings": places.place_timings(venue),
        "template_overrides": event.template_overrides or {}, "place_templates": inherited,
        "zones": [{"id": z.id, "code": z.code, "label_ar": z.label_ar, "label_en": z.label_en, "active": z.active,
                   "source": "project" if z.event_id else "place", "hidden": z.id in hidden,
                   "parked": parked.get(z.id, 0)}
                  for z in zones.order_by("event_id", "code")],
    }


class ProjectSettings(Command):
    @extend_schema(responses={200: s.ProjectSettings, **READ_REFUSALS})
    @domain_response
    def get(self, request, event_id):
        actor = actor_of(request)
        return out(s.ProjectSettings, project_settings(_project(actor, event_id, writable=False)))


class ProjectPickup(Command):
    @command_schema(s.PickupRequest, s.OkResponse)
    @idempotent_post
    @domain_response
    def post(self, request, event_id):
        actor = actor_of(request)
        d = validated(s.PickupRequest, request.data)
        places.set_project_pickup(actor, _project(actor, event_id), d["pickup_point_ar"], d["pickup_point_en"])
        return out(s.OkResponse, {"ok": True})


class ProjectTimings(Command):
    @command_schema(s.ScopedTimingsRequest, s.OkResponse)
    @idempotent_post
    @domain_response
    def post(self, request, event_id):
        actor = actor_of(request)
        places.set_project_timings(actor, _project(actor, event_id), validated(s.ScopedTimingsRequest,
                                                                               request.data)["timings"])
        return out(s.OkResponse, {"ok": True})


class ProjectTemplates(Command):
    @command_schema(s.ScopedTemplatesRequest, s.OkResponse)
    @idempotent_post
    @domain_response
    def post(self, request, event_id):
        actor = actor_of(request)
        places.set_project_templates(actor, _project(actor, event_id), validated(s.ScopedTemplatesRequest,
                                                                                 request.data)["overrides"])
        return out(s.OkResponse, {"ok": True})


class ProjectZones(Command):
    """An extra zone for this project only."""

    @command_schema(s.ZoneRequest, s.IdResponse)
    @idempotent_post
    @domain_response
    def post(self, request, event_id):
        actor = actor_of(request)
        event = _project(actor, event_id)
        d = validated(s.ZoneRequest, request.data)
        zone = places.add_zone(actor, event.venue, d["code"], d["label_ar"], d["label_en"], project=event)
        return out(s.IdResponse, {"id": zone.id})


class ProjectZoneHidden(Command):
    """Hide or show one of the place's zones in this project."""

    @command_schema(s.HiddenRequest, s.OkResponse)
    @idempotent_post
    @domain_response
    def post(self, request, event_id, zone_id):
        actor = actor_of(request)
        event = _project(actor, event_id)
        zone = ParkingZone.objects.filter(pk=zone_id, venue_id=event.venue_id, event__isnull=True).first()
        if zone is None:
            raise Http404
        places.set_zone_hidden(actor, event, zone, validated(s.HiddenRequest, request.data)["hidden"])
        return out(s.OkResponse, {"ok": True})


# --- changing and removing (ADR-0024) --------------------------------------------------------------------------------

class ProjectDetails(Command):
    @command_schema(s.UpdateProjectRequest, s.IdResponse)
    @idempotent_post
    @domain_response
    def post(self, request, event_id):
        actor = actor_of(request)
        event = _project(actor, event_id)
        d = validated(s.UpdateProjectRequest, request.data)
        starts_at = parse_local_at(event.venue, d["starts_at_local"]) if "starts_at_local" in d else None
        return out(s.IdResponse, {"id": removal.update_project(actor, event, name=d.get("name"),
                                                               starts_at=starts_at).id})


class ProjectRemoval(Command):
    """GET: what Delete would do now. POST: delete it, or archive it when it has history."""

    @extend_schema(responses={200: s.RemovalCheck, **READ_REFUSALS})
    @domain_response
    def get(self, request, event_id):
        actor = actor_of(request)
        return out(s.RemovalCheck, removal.project_check(_project(actor, event_id, writable=False)))

    @command_schema(None, s.RemovalResult)
    @idempotent_post
    @domain_response
    def post(self, request, event_id):
        actor = actor_of(request)
        return out(s.RemovalResult, {"result": removal.remove_project(actor, _project(actor, event_id,
                                                                                      writable=False))})


class ProjectRestore(Command):
    @command_schema(None, s.IdResponse)
    @idempotent_post
    @domain_response
    def post(self, request, event_id):
        actor = actor_of(request)
        return out(s.IdResponse, {"id": removal.restore_project(actor, _project(actor, event_id, writable=False)).id})


class PlaceRemoval(Command):
    @extend_schema(responses={200: s.RemovalCheck, **READ_REFUSALS})
    @domain_response
    def get(self, request, venue_id):
        actor = _admin(request)
        return out(s.RemovalCheck, removal.place_check(_place(actor, venue_id, writable=False)))

    @command_schema(None, s.RemovalResult)
    @idempotent_post
    @domain_response
    def post(self, request, venue_id):
        actor = _admin(request)
        return out(s.RemovalResult, {"result": removal.remove_place(actor, _place(actor, venue_id, writable=False))})


class PlaceRestore(Command):
    @command_schema(None, s.IdResponse)
    @idempotent_post
    @domain_response
    def post(self, request, venue_id):
        actor = _admin(request)
        return out(s.IdResponse, {"id": removal.restore_place(actor, _place(actor, venue_id, writable=False)).id})


class MapLink(Command):
    """The coordinates in a Google Maps link, a share link from the app included (ADR-0027). Admins: the map picker
    is on the Places screens."""

    @extend_schema(request=s.MapLinkRequest, responses={200: s.LatLng, 409: s.ErrorResponse, **READ_REFUSALS})
    @domain_response
    def post(self, request):
        _admin(request)
        lat, lng = maplink.resolve(validated(s.MapLinkRequest, request.data)["url"])
        return out(s.LatLng, {"lat": lat, "lng": lng})
