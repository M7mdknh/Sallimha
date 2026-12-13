"""Places and projects (ADR-0019): company ← place ← project for timings, texts and pickup point; place zones with
per-project extra and hidden zones; a new project's team copied from the last one at that place. Synthetic data;
WhatsApp results are SIMULATED."""

import pytest
from django.utils import timezone

from core.errors import DomainError
from messaging import outbox
from messaging.models import MessageOutbox
from ops.models import EventAssignment, KeyOccupancy, ParkingZone, Role
from ops.services import config, dispatch, events, intake, places
from tests.factories import make_event, make_org, make_staff, open_shift
from tests.ops.intake_helpers import park, register_and_confirm, through_photos

GUEST = "+966501234567"


@pytest.fixture
def ops(world):
    for v in world.valets:
        open_shift(world.event, v, world.supervisor)
    return world


# --- timings ---------------------------------------------------------------------------------------------------------

def test_timings_resolve_company_then_place_then_project(world):
    admin, event, venue = world.admin, world.event, world.event.venue
    config.update_timings(admin, world.org, {"offer_window_s": 40})
    assert dispatch.timings(event)["offer_window_s"] == 40
    places.set_place_timings(admin, venue, {"offer_window_s": 50})
    event.refresh_from_db()
    assert dispatch.timings(event)["offer_window_s"] == 50
    places.set_project_timings(admin, event, {"offer_window_s": 60})
    event.refresh_from_db()
    assert dispatch.timings(event)["offer_window_s"] == 60
    places.set_project_timings(admin, event, {"offer_window_s": None})  # reset: follow the place again
    event.refresh_from_db()
    assert dispatch.timings(event)["offer_window_s"] == 50


@pytest.mark.parametrize("change", [{"offer_window_s": 5}, {"no_such_timing": 30}, {"offer_window_s": "40"}])
def test_timing_values_are_checked_at_every_layer(world, change):
    with pytest.raises(DomainError, match="invalid_setting"):
        places.set_place_timings(world.admin, world.event.venue, change)
    with pytest.raises(DomainError, match="invalid_setting"):
        places.set_project_timings(world.admin, world.event, change)


def test_an_offer_window_longer_than_the_hard_limit_is_refused_on_the_resolved_values(world):
    places.set_place_timings(world.admin, world.event.venue, {"hard_limit_s": 60})
    with pytest.raises(DomainError, match="invalid_setting"):
        places.set_project_timings(world.admin, world.event, {"offer_window_s": 90})


# --- message texts and pickup point ----------------------------------------------------------------------------------

def _copy(ar, en):
    return {"ar": ar, "en": en}


def test_message_texts_resolve_company_then_place_then_project(ops):
    admin, event = ops.admin, ops.event
    company = _copy("الشركة: تم ركن مركبتك. تذكرتك {ticket}.", "Company: parked. Ticket {ticket}.")
    place = _copy("المكان: تم ركن مركبتك. تذكرتك {ticket}.", "Place: parked. Ticket {ticket}.")
    project = _copy("المشروع: تم ركن مركبتك. تذكرتك {ticket}.", "Project: parked. Ticket {ticket}.")
    config.update_templates(admin, ops.org, {"guest.parked_photo": company})
    places.set_place_templates(admin, event.venue, {"guest.parked_photo": place})
    places.set_project_templates(admin, event, {"guest.parked_photo": project})
    valet = ops.valets[0]
    ticket = register_and_confirm(valet, event, GUEST)
    intake.confirm_guest_receipt(valet, ticket, True)
    intake.record_vehicle(valet, ticket, "ABC 1234")
    intake.except_intake_requirement(ops.supervisor, ticket, "photos", "camera failure")
    intake.start_parking(valet, ticket)
    intake.record_location(valet, ticket, "A", "12")
    intake.complete_parking(valet, ticket, ticket.display_number)
    def text():  # rendered when sent, from the current settings; every parked car gets the card's text (ADR-0023)
        return outbox.render(MessageOutbox.objects.get(kind="guest.parked", ticket=ticket), timezone.now()).text

    assert text().startswith("المشروع")
    places.set_project_templates(admin, event, {"guest.parked_photo": None})
    assert text().startswith("المكان")
    places.set_place_templates(admin, event.venue, {"guest.parked_photo": None})
    assert text().startswith("الشركة")


def test_texts_keep_the_catalogue_placeholders_at_every_layer(world):
    bad = {"guest.parked": _copy("بدون رقم", "No ticket number")}
    with pytest.raises(DomainError, match="placeholders_mismatch"):
        places.set_place_templates(world.admin, world.event.venue, bad)
    with pytest.raises(DomainError, match="placeholders_mismatch"):
        places.set_project_templates(world.admin, world.event, bad)


def test_the_pickup_point_follows_the_place_unless_the_project_sets_one(world):
    event, venue = world.event, world.event.venue
    places.update_place(world.admin, venue, pickup_point_ar="البوابة ٢", pickup_point_en="Gate 2")
    event.refresh_from_db()
    assert (places.pickup_point(event, "ar"), places.pickup_point(event, "en")) == ("البوابة ٢", "Gate 2")
    places.set_project_pickup(world.admin, event, "مدخل القاعة", "the hall entrance")
    assert (places.pickup_point(event, "ar"), places.pickup_point(event, "en")) == ("مدخل القاعة", "the hall entrance")
    places.set_project_pickup(world.admin, event, "", "")
    assert places.pickup_point(event, "en") == "Gate 2"


def test_the_car_ready_message_names_the_projects_pickup_point(ops):
    from ops.services import handover

    places.set_project_pickup(ops.admin, ops.event, "مدخل القاعة", "the hall entrance")
    ticket = park(ops.valets[0], ops.event, GUEST)
    binding = ticket.bindings.get(revoked_at__isnull=True)
    handover.announce_ready(ticket, binding)
    row = MessageOutbox.objects.filter(kind__in=["guest.car_ready", "guest.ready"], ticket=ticket).latest("id")
    assert row.params["pickup_point"] == "مدخل القاعة"


# --- zones -----------------------------------------------------------------------------------------------------------

def _codes(event):
    return sorted(z.code for z in places.zones_for(event))


def test_a_project_sees_the_place_zones_plus_its_own_minus_hidden(world):
    event, other = world.event, make_event(venue=world.event.venue, name="Second night")
    places.add_zone(world.admin, event.venue, "VIP", "كبار الزوار", "VIP", project=event)
    zone_b = ParkingZone.objects.get(venue=event.venue, code="B", event__isnull=True)
    places.set_zone_hidden(world.admin, event, zone_b, True)
    assert _codes(event) == ["A", "VIP"]
    assert _codes(other) == ["A", "B"]  # another project at the same place is unaffected
    places.set_zone_hidden(world.admin, event, zone_b, False)
    assert _codes(event) == ["A", "B", "VIP"]


def test_zone_codes_never_repeat_at_a_place(world):
    event = world.event
    with pytest.raises(DomainError, match="zone_exists"):
        places.add_zone(world.admin, event.venue, "a", "مكرر", "Duplicate", project=event)
    places.add_zone(world.admin, event.venue, "C1", "مؤقت", "Temporary", project=event)
    with pytest.raises(DomainError, match="zone_exists"):
        places.add_zone(world.admin, event.venue, "C1", "دائم", "Permanent")
    other = make_event(venue=event.venue, name="Second night")
    with pytest.raises(DomainError, match="zone_exists"):  # both open at one place: no shared extra code
        places.add_zone(world.admin, event.venue, "C1", "مؤقت", "Temporary", project=other)
    type(event).objects.filter(pk=event.pk).update(status="CLOSED")
    assert places.add_zone(world.admin, event.venue, "C1", "مؤقت", "Temporary", project=other)  # reusable later


def test_a_zone_is_renamed_and_turned_off_and_on(world):
    zone = ParkingZone.objects.get(venue=world.event.venue, code="B", event__isnull=True)
    places.update_zone(world.admin, zone, label_ar="الساحة الخلفية", label_en="Back yard")
    zone.refresh_from_db()
    assert (zone.code, zone.label_ar, zone.label_en) == ("B", "الساحة الخلفية", "Back yard")  # the code never changes
    places.update_zone(world.admin, zone, active=False)
    assert "B" not in _codes(world.event)
    places.update_zone(world.admin, zone, active=True)
    assert "B" in _codes(world.event)


def _start_parking(ops):
    valet = ops.valets[0]
    ticket = register_and_confirm(valet, ops.event, GUEST)
    intake.confirm_guest_receipt(valet, ticket, True)
    through_photos(valet, ticket)
    intake.start_parking(valet, ticket)
    return valet, ticket


def test_parking_accepts_only_the_zones_the_project_shows(ops):
    event = ops.event
    zone_b = ParkingZone.objects.get(venue=event.venue, code="B", event__isnull=True)
    places.set_zone_hidden(ops.admin, event, zone_b, True)
    other = make_event(venue=event.venue, name="Second night")
    places.add_zone(ops.admin, event.venue, "X9", "أخرى", "Elsewhere", project=other)
    places.add_zone(ops.admin, event.venue, "VIP", "كبار الزوار", "VIP", project=event)
    valet, ticket = _start_parking(ops)
    for hidden_or_foreign in ("B", "X9"):
        with pytest.raises(DomainError, match="zone_invalid"):
            intake.record_location(valet, ticket, hidden_or_foreign, "1")
    intake.record_location(valet, ticket, "vip", "1")
    ticket.refresh_from_db()
    assert ticket.location_zone.code == "VIP"


def test_cars_already_parked_keep_a_zone_that_is_turned_off(ops):
    ticket = park(ops.valets[0], ops.event, GUEST, zone="B")
    zone_b = ticket.location_zone
    places.update_zone(ops.admin, zone_b, active=False)
    ticket.refresh_from_db()
    assert ticket.location_zone_id == zone_b.id


def test_the_valet_app_lists_the_projects_zones(ops):
    from tests.console.conftest import login_as

    places.add_zone(ops.admin, ops.event.venue, "VIP", "كبار الزوار", "VIP", project=ops.event)
    zone_b = ParkingZone.objects.get(venue=ops.event.venue, code="B", event__isnull=True)
    places.set_zone_hidden(ops.admin, ops.event, zone_b, True)
    work = login_as(ops.valets[0]).get("/api/valet/work").json()
    assert sorted(z["code"] for z in work["venue"]["zones"]) == ["A", "VIP"]


# --- places, projects and teams --------------------------------------------------------------------------------------

def test_a_new_project_starts_with_the_team_of_the_last_project_at_that_place(world):
    first = world.event
    later = events.create_event(world.admin, first.venue, "Next night", timezone.now())
    assert set(EventAssignment.objects.filter(event=later).values_list("staff_id", flat=True)) == \
        set(EventAssignment.objects.filter(event=first).values_list("staff_id", flat=True))
    elsewhere = places.create_place(world.admin, "Second hall", "Asia/Riyadh", 50, "المدخل", "the entrance",
                                    location=(24.70, 46.68))
    fresh = events.create_event(world.admin, elsewhere, "First night there", timezone.now())
    assert not EventAssignment.objects.filter(event=fresh).exists()


def test_a_place_is_created_with_its_own_key_board(world):
    venue = places.create_place(world.admin, "Second hall", "Asia/Riyadh", 80, "المدخل", "the entrance")
    assert (venue.org_id, venue.timezone, venue.pickup_point_en) == (world.org.id, "Asia/Riyadh", "the entrance")
    assert venue.key_stations.get().hook_count == 80
    with pytest.raises(DomainError, match="invalid_input"):
        places.create_place(world.admin, "Bad zone", "Mars/Olympus", 80, "", "")


def test_the_key_board_shrinks_only_below_hooks_in_use(ops):
    venue = ops.event.venue
    park(ops.valets[0], ops.event, GUEST, card=150)  # key tag 150 hangs on hook 150 (ADR-0026)
    assert KeyOccupancy.objects.filter(hook_number=150, released_at__isnull=True).exists()
    with pytest.raises(DomainError, match="hooks_in_use"):
        places.update_place(ops.admin, venue, hooks=100)
    places.update_place(ops.admin, venue, hooks=150)
    places.update_place(ops.admin, venue, hooks=300)
    assert venue.key_stations.get().hook_count == 300


def test_only_admins_of_the_organisation_change_places_and_projects(world):
    venue, event = world.event.venue, world.event
    zone = ParkingZone.objects.get(venue=venue, code="A", event__isnull=True)
    stranger = make_staff(make_org("Other synthetic org"), Role.ADMIN)
    for actor in (world.supervisor, stranger):
        for attempt in (lambda a: places.set_place_timings(a, venue, {"offer_window_s": 50}),
                        lambda a: places.set_project_pickup(a, event, "x", "y"),
                        lambda a: places.add_zone(a, venue, "Z", "ز", "Z"),
                        lambda a: places.update_zone(a, zone, active=False),
                        lambda a: places.set_zone_hidden(a, event, zone, True),
                        lambda a: places.update_place(a, venue, hooks=10)):
            with pytest.raises(DomainError):
                attempt(actor)


# --- the API ---------------------------------------------------------------------------------------------------------

def _post(client, url, data):
    import uuid

    return client.post(url, data, format="json", HTTP_IDEMPOTENCY_KEY=uuid.uuid4().hex)


def test_an_admin_runs_a_place_and_a_project_through_the_api(world):
    from tests.console.conftest import login_as

    admin = login_as(world.admin)
    no_pin = _post(admin, "/api/venues", {"name": "Second hall", "hooks": 60})
    assert no_pin.status_code == 400  # a place is always added with its location
    created = _post(admin, "/api/venues", {"name": "Second hall", "hooks": 60, "pickup_point_ar": "المدخل",
                                           "pickup_point_en": "the entrance",
                                           "location": {"lat": 24.7136, "lng": 46.6753}})
    assert created.status_code == 200, created.json()
    venue_id = created.json()["id"]
    zone = {"code": "p1", "label_ar": "أ", "label_en": "P1"}
    assert _post(admin, f"/api/venues/{venue_id}/zones", zone).status_code == 200
    assert _post(admin, f"/api/venues/{venue_id}/timings", {"timings": {"offer_window_s": 45}}).status_code == 200
    assert _post(admin, f"/api/venues/{venue_id}", {"hooks": 80}).status_code == 200
    place = next(p for p in admin.get("/api/venues").json() if p["id"] == venue_id)
    assert place["centre"] == {"lat": 24.7136, "lng": 46.6753}
    assert (place["key_hooks"], place["timings"], [z["code"] for z in place["zones"]]) == (80, {"offer_window_s": 45},
                                                                                           ["P1"])
    project = _post(admin, "/api/events", {"venue_id": venue_id, "name": "Wedding",
                                           "starts_at_local": "2026-12-20T19:00"})
    event_id = project.json()["id"]
    zone_id = place["zones"][0]["id"]
    extra = {"code": "VIP", "label_ar": "ك", "label_en": "VIP"}
    assert _post(admin, f"/api/events/{event_id}/zones", extra).status_code == 200
    assert _post(admin, f"/api/events/{event_id}/zones/{zone_id}/hidden", {"hidden": True}).status_code == 200
    assert _post(admin, f"/api/events/{event_id}/pickup", {"pickup_point_ar": "القاعة", "pickup_point_en": "the hall"}
                 ).status_code == 200
    assert _post(admin, f"/api/events/{event_id}/timings", {"timings": {"offer_window_s": 50}}).status_code == 200
    settings = admin.get(f"/api/events/{event_id}/settings").json()
    assert settings["timings"] == {"offer_window_s": 50} and settings["place_timings"]["offer_window_s"] == 45
    assert (settings["pickup_point_en"], settings["place_pickup_point_en"]) == ("the hall", "the entrance")
    assert sorted((z["code"], z["source"], z["hidden"]) for z in settings["zones"]) == [
        ("P1", "place", True), ("VIP", "project", False)]
    vip = next(z for z in settings["zones"] if z["code"] == "VIP")
    assert _post(admin, f"/api/zones/{vip['id']}", {"label_en": "VIP lot", "active": False}).status_code == 200
    renamed = next(z for z in admin.get(f"/api/events/{event_id}/settings").json()["zones"] if z["id"] == vip["id"])
    assert (renamed["label_en"], renamed["active"]) == ("VIP lot", False)


def test_supervisors_and_other_organisations_are_refused(world):
    from tests.console.conftest import login_as

    venue, event = world.event.venue, world.event
    zone = ParkingZone.objects.get(venue=venue, code="A", event__isnull=True)
    sup = login_as(world.supervisor)
    for url, body in ((f"/api/venues/{venue.id}/timings", {"timings": {"offer_window_s": 45}}),
                      (f"/api/events/{event.id}/pickup", {"pickup_point_ar": "x", "pickup_point_en": "y"}),
                      (f"/api/zones/{zone.id}", {"active": False})):
        assert _post(sup, url, body).status_code == 403
    assert sup.get(f"/api/events/{event.id}/settings").status_code == 403
    stranger = login_as(make_staff(make_org("Other synthetic org"), Role.ADMIN))
    assert _post(stranger, f"/api/zones/{zone.id}", {"active": False}).status_code == 404
    assert _post(stranger, f"/api/venues/{venue.id}", {"hooks": 10}).status_code == 404
    assert stranger.get(f"/api/events/{event.id}/settings").status_code == 404
    zone.refresh_from_db()
    assert zone.active


def test_a_places_location_can_be_moved_and_is_checked(world):
    from tests.console.conftest import login_as

    admin = login_as(world.admin)
    venue_id = world.event.venue_id
    moved = _post(admin, f"/api/venues/{venue_id}", {"location": {"lat": 21.4858, "lng": 39.1925}})
    assert moved.status_code == 200, moved.json()
    assert next(p for p in admin.get("/api/venues").json() if p["id"] == venue_id)["centre"] == {
        "lat": 21.4858, "lng": 39.1925}
    assert _post(admin, f"/api/venues/{venue_id}", {"location": {"lat": 120, "lng": 39}}).status_code == 400


def test_operations_lists_projects_with_live_counts_scoped_to_the_person(world):
    from ops.services import incidents
    from tests.console.conftest import login_as
    from tests.factories import assign, make_event, make_staff, open_shift
    from tests.ops.intake_helpers import park

    open_shift(world.event, world.valets[0], world.supervisor)
    park(world.valets[0], world.event, "+966501230001")
    park(world.valets[0], world.event, "+966501230002")
    incidents.open_incident(world.supervisor, world.event, "complaint", "synthetic complaint")
    other = make_event(org=world.org, name="Second night")
    rows = {r["id"]: r for r in login_as(world.admin).get("/api/events/").json()}
    assert rows[world.event.id]["counts"] == {"parked": 2, "waiting": 0, "incidents": 1}
    assert rows[other.id]["counts"] == {"parked": 0, "waiting": 0, "incidents": 0}
    elsewhere = make_staff(world.org, world.supervisor.role, name="Second supervisor")
    assign(other, elsewhere)
    assert [r["id"] for r in login_as(elsewhere).get("/api/events/").json()] == [other.id]
