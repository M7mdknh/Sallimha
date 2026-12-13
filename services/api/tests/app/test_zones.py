"""Parking zones are added by an admin as the venue needs (ADR-0015): a short code, an Arabic and an English label.
Valets see a new zone at once; codes are unique per venue; only admins of the venue's organisation add them."""

import uuid

import pytest

from core.models import AuditEvent
from ops.models import ParkingZone
from tests.app.test_valet_api import post, register, work
from tests.console.conftest import login_as
from tests.factories import open_shift, tag


@pytest.fixture
def ops(world):
    for v in world.valets:
        open_shift(world.event, v, world.supervisor)
    return world


def add_zone(client, venue_id, **fields):
    body = {"code": "D", "label_ar": "المنطقة د", "label_en": "Zone D", **fields}
    return client.post(f"/api/venues/{venue_id}/zones", body, format="json", HTTP_IDEMPOTENCY_KEY=uuid.uuid4().hex)


def test_an_admin_adds_a_zone_and_valets_can_park_in_it_at_once(ops):
    venue = ops.event.venue
    response = add_zone(login_as(ops.admin), venue.id, code=" p2 ", label_ar="الموقف الخارجي", label_en="Outside lot")
    assert response.status_code == 200, response.content
    zone = ParkingZone.objects.get(venue=venue, code="P2")
    assert (zone.label_ar, zone.label_en, zone.active) == ("الموقف الخارجي", "Outside lot", True)
    rows = login_as(ops.admin).get("/api/venues").json()
    (row,) = [v for v in rows if v["id"] == venue.id]
    assert {"id": zone.id, "code": "P2", "label_ar": "الموقف الخارجي", "label_en": "Outside lot",
            "active": True} in row["zones"]  # ADR-0019: ids and on/off for renaming and turning off
    app = login_as(ops.valets[0])
    assert "P2" in [z["code"] for z in work(app)["venue"]["zones"]]
    ticket_id = register(app)
    from tests.app.test_valet_api import photo

    for _ in range(4):
        photo(app, ticket_id)
    assert post(app, f"/api/valet/tickets/{ticket_id}/start-parking").status_code == 200
    parked = post(app, f"/api/valet/tickets/{ticket_id}/park", {"zone_code": "P2", "detail": "3",
                                                                     "hook_number": tag(ticket_id)})
    assert parked.status_code == 200, parked.content
    assert AuditEvent.objects.filter(action="venue.zone_added", entity_id=venue.id).exists()


def test_a_zone_code_is_unique_per_venue_whatever_the_case(ops):
    admin = login_as(ops.admin)
    existing = ParkingZone.objects.filter(venue=ops.event.venue).first().code
    response = add_zone(admin, ops.event.venue.id, code=existing.lower())
    assert response.status_code == 409 and response.json()["code"] == "zone_exists"


@pytest.mark.parametrize("fields, code", [
    ({"code": ""}, "zone_code_invalid"), ({"code": "ABCDEFG"}, "zone_code_invalid"),
    ({"code": "A-B"}, "zone_code_invalid"), ({"code": "A B"}, "zone_code_invalid"),
    ({"label_ar": ""}, "invalid_input"), ({"label_en": " "}, "invalid_input")])
def test_a_zone_needs_a_short_code_and_both_labels(ops, fields, code):
    before = ParkingZone.objects.count()
    response = add_zone(login_as(ops.admin), ops.event.venue.id, **fields)
    assert response.json()["code"] == code and response.status_code in (400, 409)
    assert ParkingZone.objects.count() == before


def test_an_admin_cannot_add_a_zone_to_another_organisations_venue(ops):
    from tests.factories import make_event

    foreign = make_event(name="Elsewhere").venue  # a new organisation and venue
    assert foreign.org_id != ops.event.org_id
    assert add_zone(login_as(ops.admin), foreign.id).status_code == 404
    assert not ParkingZone.objects.filter(venue=foreign, code="D").exists()


def test_only_an_admin_adds_zones(ops):
    assert add_zone(login_as(ops.supervisor), ops.event.venue.id).status_code == 403
    assert add_zone(login_as(ops.valets[0]), ops.event.venue.id).status_code == 403
    assert add_zone(login_as(ops.admin), 999_999).status_code == 404
