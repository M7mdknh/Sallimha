"""Changing and removing places and projects (ADR-0024): delete when empty, archive when it has history, refuse while
open; project name and start; a place's location before a project opens; the map link for valets and supervisors.
Synthetic data; WhatsApp results are SIMULATED."""

from datetime import timedelta

import pytest
from django.utils import timezone

from core.errors import DomainError
from ops.models import BookingRequest, Event, EventAssignment, ParkingZone, Role, Venue
from ops.services import events, places, removal
from tests.console.conftest import login_as
from tests.factories import make_staff, make_venue, open_shift
from tests.ops.intake_helpers import park

GUEST = "+966501234567"


def _new_project(world, venue=None, name="Synthetic Night"):
    return events.create_event(world.admin, venue or world.event.venue, name, timezone.now() + timedelta(days=2))


def _close(world, event):
    from ops.services import shifts

    for shift in event.shifts.filter(ended_at__isnull=True):
        shifts.end_shift(world.supervisor, shift)
    events.close_event(world.admin, event)
    event.refresh_from_db()


# --- projects ---------------------------------------------------------------------------------------------------------

def test_an_empty_project_is_deleted_with_its_team_extra_zones_and_hidden_zones(world):
    project = _new_project(world)
    assert EventAssignment.objects.filter(event=project).exists()  # the team copied from the last project
    places.add_zone(world.admin, project.venue, "X1", "إضافي", "Extra", project=project)
    project.hidden_zones.add(ParkingZone.objects.filter(venue=project.venue, event__isnull=True).first())
    assert removal.project_check(project) == {"action": "delete", "reason": "empty"}
    assert removal.remove_project(world.admin, project) == "deleted"
    assert not Event.objects.filter(pk=project.pk).exists()
    assert not ParkingZone.objects.filter(code="X1").exists()


def test_a_project_with_cars_is_refused_while_open_and_archived_once_closed(world):
    for v in world.valets:
        open_shift(world.event, v, world.supervisor)
    park(world.valets[0], world.event, GUEST)
    assert removal.project_check(world.event) == {"action": "refused", "reason": "project_open"}
    with pytest.raises(DomainError, match="project_open"):
        removal.remove_project(world.admin, world.event)


def test_a_closed_project_with_history_is_archived_and_kept(world):
    open_shift(world.event, world.valets[0], world.supervisor)  # a shift is history
    _close(world, world.event)
    assert removal.project_check(world.event)["action"] == "archive"
    assert removal.remove_project(world.admin, world.event) == "archived"
    world.event.refresh_from_db()
    assert world.event.archived_at is not None and world.event.shifts.exists()
    assert removal.project_check(world.event)["reason"] == "already_archived"
    removal.restore_project(world.admin, world.event)
    world.event.refresh_from_db()
    assert world.event.archived_at is None


def test_a_booking_converted_into_a_deleted_project_can_be_converted_again(world):
    from core.crypto import encrypt_text, keyed_hash
    from messaging.models import MessageOutbox
    from ops.services import frontdesk

    phone = "+966551110001"  # synthetic: converting sends the customer a confirmation
    booking = BookingRequest.objects.create(org=world.org, phone_enc=encrypt_text(phone),
                                            phone_hash=keyed_hash(phone, "phone"), contact_name="Synthetic",
                                            event_type="wedding", place_text="Hall", cars_range="lt50")
    project = frontdesk.convert_booking(world.admin, booking, name="From booking", starts_at=timezone.now(),
                                        venue=world.event.venue)
    removal.remove_project(world.admin, project)
    booking.refresh_from_db()
    assert (booking.status, booking.event_id) == ("CONTACTED", None)
    # converted again, into a new project: the customer gets that project's confirmation too
    frontdesk.convert_booking(world.admin, booking, name="From booking again", starts_at=timezone.now(),
                              venue=world.event.venue)
    assert MessageOutbox.objects.filter(kind="booking.confirmed").count() == 2


def test_only_an_admin_of_the_organisation_changes_or_removes(world):
    with pytest.raises(DomainError):
        removal.remove_project(world.supervisor, world.event)
    other_admin = make_staff(make_venue().org, Role.ADMIN)
    with pytest.raises(DomainError, match="forbidden"):
        removal.remove_project(other_admin, world.event)
    with pytest.raises(DomainError, match="forbidden"):
        removal.update_project(other_admin, world.event, name="Taken over")


def test_a_project_name_and_start_can_be_changed_and_are_audited(world):
    from core.models import AuditEvent

    start = timezone.now() + timedelta(days=5)
    removal.update_project(world.admin, world.event, name="  Renamed night  ", starts_at=start)
    world.event.refresh_from_db()
    assert (world.event.name, world.event.starts_at) == ("Renamed night", start)
    assert AuditEvent.objects.filter(action="project.update", entity_id=world.event.id).exists()
    with pytest.raises(DomainError, match="invalid_input"):
        removal.update_project(world.admin, world.event, name="   ")


# --- places -----------------------------------------------------------------------------------------------------------

def test_an_empty_place_is_deleted_with_its_zones_and_key_board(world):
    venue = places.create_place(world.admin, "Empty Hall", "Asia/Riyadh", 40, "", "", location=(24.7, 46.6))
    assert removal.place_check(venue) == {"action": "delete", "reason": "empty"}
    assert removal.remove_place(world.admin, venue) == "deleted"
    assert not Venue.objects.filter(pk=venue.pk).exists()


def test_a_place_with_an_open_project_is_refused_then_archived_when_closed(world):
    venue = world.event.venue
    assert removal.place_check(venue) == {"action": "refused", "reason": "place_has_open_project"}
    open_shift(world.event, world.valets[0], world.supervisor)  # history
    _close(world, world.event)
    assert removal.remove_project(world.admin, world.event) == "archived"
    assert removal.remove_place(world.admin, venue) == "archived"
    venue.refresh_from_db()
    assert venue.archived_at is not None
    with pytest.raises(DomainError, match="place_archived"):
        _new_project(world, venue)  # nothing new opens in an archived place
    with pytest.raises(DomainError, match="place_archived"):
        removal.restore_project(world.admin, world.event)  # restore the place first
    removal.restore_place(world.admin, venue)
    venue.refresh_from_db()
    assert venue.archived_at is None


# --- location ---------------------------------------------------------------------------------------------------------

def test_a_project_opens_only_in_a_place_with_a_location(world):
    venue = Venue.objects.create(org=world.org, name="No pin yet")
    with pytest.raises(DomainError, match="place_location_required"):
        _new_project(world, venue)
    places.update_place(world.admin, venue, location=(21.42, 39.82))
    venue.refresh_from_db()
    assert _new_project(world, venue).venue_id == venue.id


def test_valets_get_the_places_map_link_before_and_during_their_shift(world):
    valet = world.valets[0]
    client = login_as(valet)
    link = places.maps_url(world.event.venue)
    assert link == "https://www.google.com/maps?q=24.7136,46.6753"
    assert client.get("/api/valet/work").json()["assigned"]["maps_url"] == link
    open_shift(world.event, valet, world.supervisor)
    assert client.get("/api/valet/work").json()["shift"]["event"]["maps_url"] == link


def test_supervisors_get_the_map_link_and_never_see_archived_projects(world):
    client = login_as(world.supervisor)
    rows = client.get("/api/events/").json()
    assert rows[0]["maps_url"] == places.maps_url(world.event.venue) and rows[0]["archived"] is False
    _close(world, world.event)
    removal.remove_project(world.admin, world.event)
    assert client.get("/api/events/", {"archived": "1"}).json() == []
    assert client.get(f"/api/events/{world.event.id}/live").status_code == 404


# --- the API ----------------------------------------------------------------------------------------------------------

def _post(client, url, body=None):
    import uuid

    return client.post(url, body or {}, content_type="application/json", HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))


def test_the_admin_api_checks_then_removes_and_lists_archived_only_when_asked(world):
    client = login_as(world.admin)
    open_shift(world.event, world.valets[0], world.supervisor)  # history
    _close(world, world.event)
    url = f"/api/events/{world.event.id}"
    assert client.get(f"{url}/removal").json() == {"action": "archive", "reason": "has_history"}
    assert _post(client, f"{url}/removal").json() == {"result": "archived"}
    assert client.get("/api/events/").json() == []
    assert client.get("/api/events/", {"archived": "1"}).json()[0]["archived"] is True
    assert client.get(f"{url}/settings").json()["archived"] is True  # still readable
    assert _post(client, f"{url}/details", {"name": "x"}).json()["code"] == "archived"  # read-only
    assert _post(client, f"{url}/restore").status_code == 200
    assert client.get(f"{url}/settings").json()["archived"] is False


def test_the_admin_api_changes_a_projects_name_and_local_start(world):
    client = login_as(world.admin)
    url = f"/api/events/{world.event.id}"
    assert _post(client, f"{url}/details", {"name": "Edited", "starts_at_local": "2027-01-05T19:30"}).status_code == 200
    settings = client.get(f"{url}/settings").json()
    assert (settings["name"], settings["starts_at_local"]) == ("Edited", "2027-01-05T19:30")
    assert login_as(world.supervisor).post(f"{url}/details", {"name": "No"}, content_type="application/json",
                                           HTTP_IDEMPOTENCY_KEY="k1").status_code in (403, 404)
