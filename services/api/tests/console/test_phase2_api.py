"""Phase 2 console endpoints: server-side role matrix (AT-20, AT-59), contract shapes and audited actions."""

import uuid
from datetime import UTC

import pytest

from ops.models import Incident, Role, Ticket
from tests.console.conftest import login_as
from tests.factories import make_staff, open_shift
from tests.ops.intake_helpers import park


def _version(client):
    return client.get("/api/config").json()["version"]


def post(client, url, data=None):
    return client.post(url, data or {}, format="json", HTTP_IDEMPOTENCY_KEY=uuid.uuid4().hex)


@pytest.fixture
def ops(world):
    for v in world.valets:
        open_shift(world.event, v, world.supervisor)
    world.second_admin = make_staff(world.org, Role.ADMIN, name="Second admin")
    return world


def test_incident_lifecycle_role_matrix(ops):
    ticket = park(ops.valets[0], ops.event)
    sup, mgr = login_as(ops.supervisor), login_as(ops.manager)
    resp = post(sup, f"/api/tickets/{ticket.id}/open-incident", {"category": "damage", "description": "Scratch"})
    assert resp.status_code == 200
    incident_id = resp.json()["id"]
    assert post(sup, f"/api/incidents/{incident_id}/notes", {"text": "Asked for photos"}).status_code == 200
    assert post(sup, f"/api/incidents/{incident_id}/resolve", {"outcome": "x"}).status_code == 403
    assert post(mgr, f"/api/incidents/{incident_id}/resolve", {"outcome": "Pre-existing"}).status_code == 200
    listing = sup.get(f"/api/events/{ops.event.id}/incidents").json()
    assert listing[0]["status"] == "RESOLVED"
    detail = sup.get(f"/api/incidents/{incident_id}").json()
    assert detail["notes"][0]["text"] == "Asked for photos" and detail["resolution"] == "Pre-existing"
    assert Incident.objects.get(pk=incident_id).resolved_by == ops.manager


@pytest.mark.whatsapp_staff
def test_hold_relocation_and_unclaimed_actions(ops):
    ticket = park(ops.valets[0], ops.event, hook=33)
    sup, mgr = login_as(ops.supervisor), login_as(ops.manager)
    hold = post(sup, f"/api/tickets/{ticket.id}/place-hold",
                {"reason": "Key check", "blocks_dispatch": True, "blocks_handover": True})
    assert hold.status_code == 200
    assert post(sup, f"/api/tickets/{ticket.id}/clear-hold", {"hold_id": hold.json()["id"],
                                                              "reason": "Key found"}).status_code == 200
    start = post(sup, f"/api/tickets/{ticket.id}/relocate-start", {"to_staff_id": ops.valets[1].id,
                                                                   "reason": "Lane"})
    assert start.status_code == 200
    move = {"zone_code": "B", "detail": "9", "hook_number": 34, "confirmed_via": "in_person"}
    refused = post(sup, f"/api/tickets/{ticket.id}/relocate-complete", move)
    assert refused.status_code == 409 and refused.json()["code"] == "not_accepted"  # assigned is not moved
    assert "relocate_complete" not in sup.get(f"/api/tickets/{ticket.id}").json()["allowed_actions"]
    from ops.models import Task
    from tests.ops.test_relocation import _offer_button
    from tests.wa import tap

    tap(ops.valets[1].phone_e164, _offer_button(Task.objects.get(pk=start.json()["id"]), "accept"))
    assert "relocate_complete" in sup.get(f"/api/tickets/{ticket.id}").json()["allowed_actions"]
    assert post(sup, f"/api/tickets/{ticket.id}/relocate-complete", move).status_code == 200
    assert post(sup, f"/api/tickets/{ticket.id}/propose-unclaimed",
                {"custodian": "Security", "plan": "Overnight"}).status_code == 200
    assert post(sup, f"/api/tickets/{ticket.id}/approve-unclaimed").status_code == 403
    assert post(mgr, f"/api/tickets/{ticket.id}/approve-unclaimed").status_code == 200
    assert Ticket.objects.get(pk=ticket.pk).state == "UNCLAIMED"
    assert post(sup, f"/api/tickets/{ticket.id}/release-carryover",
                {"method": "collected_verified", "note": "x"}).status_code == 403
    assert post(mgr, f"/api/tickets/{ticket.id}/release-carryover",
                {"method": "collected_verified", "note": "Owner verified in person"}).status_code == 200
    register = mgr.get("/api/carryover").json()
    assert register == []


def test_directory_config_and_integrations_role_matrix(ops):
    """Everything that needed a manager, an admin or a super admin now needs ADMIN; a supervisor gets none of it."""
    sup, adm = login_as(ops.supervisor), login_as(ops.admin)
    for url in ("/api/staff", "/api/config", "/api/integrations/whatsapp"):
        assert sup.get(url).status_code == 403
        assert adm.get(url).status_code == 200
    created = post(adm, "/api/staff", {"full_name": "New Valet", "phone": "+966551239999", "role": "VALET",
                                       "password": "river-stone-91"})
    assert created.status_code == 200
    staff_id = created.json()["id"]
    assert post(adm, f"/api/staff/{staff_id}/role", {"role": "MANAGER"}).status_code == 400  # no such role
    assert post(adm, f"/api/staff/{staff_id}/role", {"role": "SUPERVISOR"}).status_code == 409  # needs a password
    assert post(adm, f"/api/staff/{staff_id}/role", {"role": "SUPERVISOR",
                                                     "password": "quiet-harbour-lantern-58"}).status_code == 200
    assert post(adm, f"/api/staff/{staff_id}/deactivate", {"reason": "Left"}).status_code == 200
    timings = {"version": _version(adm), "timings": {"offer_window_s": 40}}
    assert post(sup, "/api/config/timings", timings).status_code == 403
    assert post(adm, "/api/config/timings", timings).status_code == 200
    integration = adm.get("/api/integrations/whatsapp").json()
    assert integration["status"] == "simulated" and "token" not in str(integration).lower().replace("_configured", "")
    assert post(adm, f"/api/staff/{ops.second_admin.id}/mfa").status_code == 404  # no second factor (ADR-0018)
    # A controlled team (ADR-0018): an admin sets any password in the organisation, another admin's included.
    assert post(adm, f"/api/staff/{ops.second_admin.id}/password",
                {"password": "quiet-harbour-lantern-58"}).status_code == 200


def test_exports_and_reports(ops):
    park(ops.valets[0], ops.event, phone="+966501000099")
    sup, mgr, adm = login_as(ops.supervisor), login_as(ops.manager), login_as(ops.admin)
    assert sup.get(f"/api/events/{ops.event.id}/report").status_code == 403
    assert mgr.get(f"/api/events/{ops.event.id}/report").json()["outcomes"]["PARKED"] == 1
    tickets_csv = mgr.get(f"/api/events/{ops.event.id}/export/tickets.csv")
    body = b"".join(tickets_csv.streaming_content).decode() if tickets_csv.streaming else tickets_csv.content.decode()
    assert tickets_csv["Content-Type"].startswith("text/csv") and "966501000099" not in body
    assert sup.get(f"/api/events/{ops.event.id}/export/guest-phones.csv").status_code == 403
    assert sup.get(f"/api/events/{ops.event.id}/export/tickets.csv").status_code == 403
    phones = adm.get(f"/api/events/{ops.event.id}/export/guest-phones.csv")
    assert phones.status_code == 200 and "+966501000099" in phones.content.decode()


def test_opening_check_and_dead_letters(ops):
    sup, adm = login_as(ops.supervisor), login_as(ops.admin)
    check = sup.get(f"/api/events/{ops.event.id}/opening-check").json()
    assert check["ok"] is False and "worker" in check["causes"]
    assert sup.get("/api/ops/dead-letters").status_code == 403
    assert adm.get("/api/ops/dead-letters").json() == []


def test_event_create_and_close(ops):
    mgr = login_as(ops.manager)
    venues = mgr.get("/api/venues").json()
    created = post(mgr, "/api/events", {"venue_id": venues[0]["id"], "name": "New night",
                                        "starts_at_local": "2026-11-20T18:00"})
    assert created.status_code == 200
    assert post(mgr, f"/api/events/{created.json()['id']}/close").status_code == 200
    assert post(login_as(ops.supervisor), "/api/events", {"venue_id": venues[0]["id"], "name": "x",
                                                          "starts_at_local": "2026-11-20T18:00"}).status_code == 403


def test_ticket_export_neutralises_spreadsheet_formulas(ops):
    ticket = park(ops.valets[0], ops.event)
    Ticket.objects.filter(pk=ticket.pk).update(vehicle_plate='=HYPERLINK("http://x","y")')
    body = login_as(ops.manager).get(f"/api/events/{ops.event.id}/export/tickets.csv").content.decode()
    assert "'=HYPERLINK" in body and ',=HYPERLINK' not in body


def test_event_create_rejects_another_orgs_venue_as_not_found(ops):
    from tests.factories import make_org, make_venue

    foreign = make_venue(make_org("Other Org"), name="Elsewhere")
    resp = post(login_as(ops.manager), "/api/events", {"venue_id": foreign.id, "name": "x",
                                                       "starts_at_local": "2026-11-20T18:00"})
    assert resp.status_code == 404


@pytest.mark.whatsapp_staff
def test_admin_operations_round_trip(ops, settings):
    from django.utils import timezone

    from messaging import outbox
    from messaging.models import MessageOutbox, SimulatorControl

    adm, mgr = login_as(ops.admin), login_as(ops.manager)
    SimulatorControl.set_next("permanent")
    dead = outbox.enqueue("valet.available_ok", staff=ops.valets[0], template="valet.available_ok", params={},
                          dedupe_key="api-dead")
    outbox.send_due(timezone.now())
    listing = adm.get("/api/ops/dead-letters").json()
    assert [r["id"] for r in listing] == [dead.id] and listing[0]["recipient"] == ops.valets[0].full_name
    assert post(adm, f"/api/ops/dead-letters/{dead.id}/replay").json() == {"ok": True}
    assert MessageOutbox.objects.get(pk=dead.pk).status != MessageOutbox.Status.DEAD

    ticket = park(ops.valets[0], ops.event, hook=41)
    post(login_as(ops.supervisor), f"/api/tickets/{ticket.id}/propose-unclaimed",
         {"custodian": "Security", "plan": "Overnight"})
    post(mgr, f"/api/tickets/{ticket.id}/approve-unclaimed")
    [row] = mgr.get("/api/carryover").json()
    assert row["ticket_id"] == ticket.id and row["status"] == "APPROVED" and row["hook"] == 41
    assert row["event"] == ops.event.name and row["event_id"] == ops.event.id and row["location"].startswith("A")

    days = {"version": _version(adm), "retention_days": {"guest_contact": 30}}
    assert post(adm, "/api/config/retention", days).status_code == 200
    assert adm.get("/api/config").json()["retention_days"]["guest_contact"] == 30
    assert set(post(adm, "/api/retention/apply").json()) == {"guest_contact", "intake_photos", "incident_evidence",
                                                             "guest_inbox", "guest_replies", "front_desk"}

    copy = {"ar": "تم ركن مركبتك يا ضيفنا. تذكرتك {ticket}.", "en": "Parked. Ticket {ticket}."}
    override = {"version": _version(adm), "overrides": {"guest.parked": copy}}
    assert post(adm, "/api/config/templates", override).status_code == 200
    assert adm.get("/api/config").json()["template_overrides"] == {"guest.parked": copy}
    reset = {"version": _version(adm), "overrides": {"guest.parked": None}}
    assert post(adm, "/api/config/templates", reset).status_code == 200
    assert adm.get("/api/config").json()["template_overrides"] == {}

    leaver = make_staff(ops.org, Role.VALET)
    post(mgr, f"/api/staff/{leaver.id}/deactivate", {"reason": "Season ended"})
    assert post(mgr, f"/api/staff/{leaver.id}/reactivate").status_code == 200


def test_me_reports_simulator_availability(ops, settings):
    sup = login_as(ops.supervisor)
    assert sup.get("/api/auth/me").json()["simulator"] is True
    settings.SIMULATOR_ENABLED = False
    assert sup.get("/api/auth/me").json()["simulator"] is False


def test_ticket_finder_by_number_or_plate_is_event_scoped(ops):
    ticket = park(ops.valets[0], ops.event, hook=52)
    Ticket.objects.filter(pk=ticket.pk).update(vehicle_plate="XYZ 4821")
    sup = login_as(ops.supervisor)
    by_number = sup.get(f"/api/events/{ops.event.id}/tickets", {"q": f"#{ticket.display_number}"}).json()
    assert [r["id"] for r in by_number] == [ticket.id]
    assert by_number[0]["state"] == "PARKED" and by_number[0]["hook"] == 52
    assert [r["id"] for r in sup.get(f"/api/events/{ops.event.id}/tickets", {"q": "xyz"}).json()] == [ticket.id]
    # Digits also match the plate, since many plates are mostly numbers.
    assert [r["id"] for r in sup.get(f"/api/events/{ops.event.id}/tickets", {"q": "4821"}).json()] == [ticket.id]
    assert sup.get(f"/api/events/{ops.event.id}/tickets", {"q": ""}).json() == []
    # A long run of digits (e.g. part of a plate) is not a ticket number and must not overflow the query.
    long_digits = sup.get(f"/api/events/{ops.event.id}/tickets", {"q": "9" * 40})
    assert long_digits.status_code == 200 and long_digits.json() == []

    from tests.factories import make_event, make_org, make_venue

    foreign = make_event(make_venue(make_org("Other Org")))
    assert sup.get(f"/api/events/{foreign.id}/tickets", {"q": "1"}).status_code == 404



def test_a_ticket_number_copied_from_a_customer_message_is_found(ops):
    """Customer messages wrap the ticket number in invisible isolation marks (AT-38); a supervisor who pastes the
    number from such a message must still find the ticket (B14-05)."""
    from messaging.catalogue import isolate_identifiers

    ticket = park(ops.valets[0], ops.event, hook=53)
    Ticket.objects.filter(pk=ticket.pk).update(vehicle_plate="QRS 5310")
    pasted = isolate_identifiers({"ticket": f"#{ticket.display_number:03d}"})["ticket"]
    assert pasted != f"#{ticket.display_number:03d}"  # the marks are really there
    sup = login_as(ops.supervisor)
    found = sup.get(f"/api/events/{ops.event.id}/tickets", {"q": f" {pasted}\u200f"}).json()
    assert [r["id"] for r in found] == [ticket.id]
    plate = sup.get(f"/api/events/{ops.event.id}/tickets", {"q": "\u2066QRS\u2069"}).json()
    assert [r["id"] for r in plate] == [ticket.id]

@pytest.mark.whatsapp_staff
def test_unknown_outcome_sends_are_visible_and_resent_only_on_explicit_replay(ops):
    """docs/03: ambiguous sends are never resent automatically; the operator decides, once, audited."""
    from django.utils import timezone

    from core.models import AuditEvent
    from messaging import outbox
    from messaging.models import MessageOutbox, SimulatedMessage, SimulatorControl

    adm = login_as(ops.admin)
    SimulatorControl.set_next("unknown")
    row = outbox.enqueue("valet.available_ok", staff=ops.valets[0], template="valet.available_ok", params={},
                        dedupe_key="api-unknown")
    outbox.send_due(timezone.now())
    assert MessageOutbox.objects.get(pk=row.pk).status == MessageOutbox.Status.DELIVERY_UNKNOWN
    sent = SimulatedMessage.objects.filter(direction="out", outbox_id=row.pk)
    assert sent.count() == 1  # the simulated provider received it; only the response was lost
    outbox.send_due(timezone.now())
    assert sent.count() == 1  # the worker never resends it on its own

    [listed] = adm.get("/api/ops/dead-letters").json()
    assert listed["id"] == row.id and listed["status"] == "DELIVERY_UNKNOWN"
    assert post(adm, f"/api/ops/dead-letters/{row.id}/replay").json() == {"ok": True}
    # Re-queued: it no longer awaits an operator, so a second, separate replay finds nothing to do.
    assert post(adm, f"/api/ops/dead-letters/{row.id}/replay").status_code == 404
    outbox.send_due(timezone.now())
    assert sent.count() == 2  # resent once, by explicit operator decision (a duplicate is the known cost)
    assert AuditEvent.objects.filter(action="outbox.replay", entity_id=row.id).exists()


def test_manager_only_carryover_actions_are_not_offered_to_supervisors(ops):
    ticket = park(ops.valets[0], ops.event, hook=61)
    sup, mgr = login_as(ops.supervisor), login_as(ops.manager)
    post(sup, f"/api/tickets/{ticket.id}/propose-unclaimed", {"custodian": "Security", "plan": "Overnight"})
    assert "approve_unclaimed" not in sup.get(f"/api/tickets/{ticket.id}").json()["allowed_actions"]
    assert "approve_unclaimed" in mgr.get(f"/api/tickets/{ticket.id}").json()["allowed_actions"]
    post(mgr, f"/api/tickets/{ticket.id}/approve-unclaimed")
    assert "release_carryover" not in sup.get(f"/api/tickets/{ticket.id}").json()["allowed_actions"]
    assert "release_carryover" in mgr.get(f"/api/tickets/{ticket.id}").json()["allowed_actions"]


def test_relocation_cancel_over_http(ops):
    ticket = park(ops.valets[0], ops.event, hook=36)
    sup = login_as(ops.supervisor)
    post(sup, f"/api/tickets/{ticket.id}/relocate-start", {"to_staff_id": ops.valets[1].id, "reason": "Lane"})
    assert "relocate_cancel" in sup.get(f"/api/tickets/{ticket.id}").json()["allowed_actions"]
    resp = post(sup, f"/api/tickets/{ticket.id}/relocate-cancel", {"reason": "Not needed", "car_returned": False})
    assert resp.status_code == 200
    assert "relocate_start" in sup.get(f"/api/tickets/{ticket.id}").json()["allowed_actions"]


def test_event_start_is_entered_in_the_venues_time_zone(ops):
    """R13: the console used the browser's zone; the venue's zone (default Asia/Riyadh) is now authoritative."""
    from datetime import datetime

    from ops.models import Event, Venue

    mgr = login_as(ops.manager)
    venue = Venue.objects.get(pk=ops.event.venue_id)
    row = next(v for v in mgr.get("/api/venues").json() if v["id"] == venue.id)
    assert row["time_zone"] == "Asia/Riyadh"
    created = post(mgr, "/api/events", {"venue_id": venue.id, "name": "Riyadh night",
                                        "starts_at_local": "2026-12-01T19:00"}).json()
    assert Event.objects.get(pk=created["id"]).starts_at == datetime(2026, 12, 1, 16, 0, tzinfo=UTC)
    Venue.objects.filter(pk=venue.id).update(timezone="Asia/Dubai")
    other = post(mgr, "/api/events", {"venue_id": venue.id, "name": "Dubai night",
                                      "starts_at_local": "2026-12-01T19:00"}).json()
    assert Event.objects.get(pk=other["id"]).starts_at == datetime(2026, 12, 1, 15, 0, tzinfo=UTC)
    offset = post(mgr, "/api/events", {"venue_id": venue.id, "name": "x", "starts_at_local": "2026-12-01T19:00+05:00"})
    assert offset.status_code == 409 and offset.json()["code"] == "invalid_time"
    listed = next(e for e in mgr.get("/api/events/").json() if e["id"] == other["id"])
    assert listed["time_zone"] == "Asia/Dubai"
