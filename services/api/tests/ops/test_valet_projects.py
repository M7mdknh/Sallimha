"""Valets enter a project themselves, and the project shows who did what (ADR-0030). Synthetic people and cars."""

import uuid
from datetime import timedelta

from django.utils import timezone

from core.models import AuditEvent
from ops.models import Shift, Task, Ticket
from tests.console.conftest import login_as
from tests.factories import assign, make_event, make_staff, make_ticket, open_shift


def _post(client, url, data=None):
    return client.post(url, data or {}, format="json", HTTP_IDEMPOTENCY_KEY=uuid.uuid4().hex)


def test_a_valet_sees_their_open_projects_and_enters_one(world):
    valet = world.valets[0]
    other = make_event(org=world.org, name="Another night")
    assign(other, valet)
    closed = make_event(org=world.org, name="Closed night")
    assign(closed, valet)
    closed.status = closed.Status.CLOSED
    closed.save(update_fields=["status"])
    make_event(org=world.org, name="Not my team")  # never listed: not on its team
    client = login_as(valet)
    work = client.get("/api/valet/work").json()
    assert work["shift"] is None
    assert {p["name"] for p in work["projects"]} == {world.event.name, "Another night"}

    entered = _post(client, "/api/valet/check-in", {"event_id": other.id})
    assert entered.status_code == 200, entered.json()
    shift = Shift.objects.get(staff=valet, ended_at__isnull=True)
    assert (shift.event_id, shift.started_by_id) == (other.id, valet.id)
    assert AuditEvent.objects.filter(action="shift.check_in", entity_id=shift.id).exists()
    work = client.get("/api/valet/work").json()
    assert work["shift"]["event"]["name"] == "Another night" and work["projects"] == []
    # a second tap is the same entry; another project needs leaving this one first
    assert _post(client, "/api/valet/check-in", {"event_id": other.id}).json()["shift_id"] == shift.id
    refused = _post(client, "/api/valet/check-in", {"event_id": world.event.id})
    assert refused.status_code == 409 and refused.json()["code"] == "shift_already_open"
    assert refused.json()["project"] == "Another night"


def test_a_valet_cannot_enter_a_project_off_their_team_or_closed(world):
    valet = world.valets[0]
    client = login_as(valet)
    stranger = make_event(org=world.org, name="Not my team")
    refused = _post(client, "/api/valet/check-in", {"event_id": stranger.id})
    assert refused.status_code == 409 and refused.json()["code"] == "not_on_project_team"
    elsewhere = make_event(name="Other company")  # another organisation: looks the same as not on the team
    assert _post(client, "/api/valet/check-in", {"event_id": elsewhere.id}).json()["code"] == "not_on_project_team"
    world.event.status = world.event.Status.CLOSED
    world.event.save(update_fields=["status"])
    assert _post(client, "/api/valet/check-in", {"event_id": world.event.id}).json()["code"] == "event_closed"
    assert not Shift.objects.filter(staff=valet).exists()
    # supervisors and admins do not use the valet app
    assert _post(login_as(world.supervisor), "/api/valet/check-in", {"event_id": world.event.id}).status_code == 403


def test_leaving_is_refused_while_holding_a_car_and_audited_when_done(world):
    valet = world.valets[0]
    client = login_as(valet)
    assert _post(client, "/api/valet/check-in", {"event_id": world.event.id}).status_code == 200
    ticket = make_ticket(world.event, valet, state="RECEIVED")
    task = Task.objects.create(event=world.event, ticket=ticket, type=Task.Type.INTAKE, assignee=valet,
                               status=Task.Status.ACCEPTED, reserved_at=timezone.now())
    refused = _post(client, "/api/valet/check-out")
    assert refused.status_code == 409 and refused.json()["code"] == "custody_open"
    task.status = Task.Status.COMPLETED
    task.save(update_fields=["status"])
    assert _post(client, "/api/valet/check-out").json() == {"left": True}
    shift = Shift.objects.get(staff=valet)
    assert shift.ended_by_id == valet.id and shift.ended_at is not None
    assert AuditEvent.objects.filter(action="shift.check_out", entity_id=shift.id).exists()
    assert _post(client, "/api/valet/check-out").json() == {"left": False}  # nothing left to leave


def test_the_project_shows_who_did_what_including_valets_who_left(world):
    from ops.models import ParkingZone

    a, b = world.valets[0], world.valets[1]
    now = timezone.now()
    zone = ParkingZone.objects.filter(venue=world.event.venue).first()
    shift_a = open_shift(world.event, a, world.supervisor)
    open_shift(world.event, b, world.supervisor)
    first = make_ticket(world.event, a, state="DELIVERED", vehicle_plate="س ل م ١ | Z L S 1", parked_by=a,
                        location_zone=zone,
                        parked_at=now - timedelta(minutes=50), ready_at=now - timedelta(minutes=5),
                        delivered_by=b, delivered_at=now - timedelta(minutes=4))
    second = make_ticket(world.event, b, state="PARKED", parked_by=b, parked_at=now - timedelta(minutes=20),
                         location_zone=zone)
    Ticket.objects.filter(pk=first.pk).update(created_at=now - timedelta(minutes=55))  # registered before parking
    Ticket.objects.filter(pk=second.pk).update(created_at=now - timedelta(minutes=25))
    shift_a.ended_at = now - timedelta(minutes=2)
    shift_a.ended_by = a
    shift_a.save(update_fields=["ended_at", "ended_by"])

    sup = login_as(world.supervisor)
    body = sup.get(f"/api/events/{world.event.id}/team-work").json()
    people = {m["name"]: m for m in body["members"]}
    assert people[a.full_name]["status"] == "left" and people[a.full_name]["left_at"] is not None
    left = people[a.full_name]
    assert (left["registered"], left["parked"], left["delivered"]) == (1, 1, 0)  # their work stays after they left
    assert (people[b.full_name]["status"], people[b.full_name]["parked"], people[b.full_name]["delivered"]) == (
        "available", 1, 1)
    car = next(c for c in body["cars"] if c["ticket_id"] == first.id)
    assert (car["registered_by"], car["parked_by"], car["delivered_by"]) == (a.full_name, a.full_name, b.full_name)
    assert body["cars"][0]["ticket_id"] == first.id  # the latest activity first: delivered four minutes ago
    # the admin dashboard reads the same rows
    board = login_as(world.admin).get(f"/api/dashboard?event={world.event.id}").json()
    assert {m["name"] for m in board["team"]["members"]} == set(people)
    assert board["cars_log"][0]["delivered_by"] == b.full_name


def test_a_supervisor_sees_who_did_what_only_in_their_projects(world):
    other = make_event(org=world.org, name="Not theirs")
    supervisor = login_as(world.supervisor)
    assert supervisor.get(f"/api/events/{other.id}/team-work").status_code == 404
    assert login_as(world.valets[0]).get(f"/api/events/{world.event.id}/team-work").status_code == 403
    assert make_staff(world.org).role == "VALET"
