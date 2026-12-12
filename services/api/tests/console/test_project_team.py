"""The project page's team card (ADR-0025): admins and the project's supervisors put valets and supervisors on the
team or take them off. Synthetic data."""

import uuid

import pytest

from core.errors import DomainError
from ops.models import EventAssignment, Role
from ops.services import staffdir
from tests.console.conftest import login_as
from tests.factories import make_event, make_staff, open_shift


def _post(client, event_id, staff_id, member):
    return client.post(f"/api/events/{event_id}/team", {"staff_id": staff_id, "member": member},
                       content_type="application/json", HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))


def _on_team(event, staff) -> bool:
    return EventAssignment.objects.filter(event=event, staff=staff).exists()


def test_the_projects_supervisor_adds_and_removes_valets_and_supervisors(world):
    newcomer = make_staff(world.org, Role.VALET, name="New valet")
    other_supervisor = make_staff(world.org, Role.SUPERVISOR, name="Second supervisor")
    client = login_as(world.supervisor)
    live = client.get(f"/api/events/{world.event.id}/live").json()
    assert {p["staff_id"] for p in live["joinable"]} >= {newcomer.id, other_supervisor.id}
    for person in (newcomer, other_supervisor):
        assert _post(client, world.event.id, person.id, True).status_code == 200
        assert _on_team(world.event, person)
    assert _post(client, world.event.id, newcomer.id, False).status_code == 200
    assert not _on_team(world.event, newcomer)


def test_an_admin_manages_the_team_too(world):
    newcomer = make_staff(world.org, Role.VALET, name="New valet")
    assert _post(login_as(world.admin), world.event.id, newcomer.id, True).status_code == 200
    assert _on_team(world.event, newcomer)


def test_someone_on_shift_is_removed_only_after_the_shift(world):
    valet = world.valets[0]
    open_shift(world.event, valet, world.supervisor)
    response = _post(login_as(world.supervisor), world.event.id, valet.id, False)
    assert response.json()["code"] == "shift_open" and _on_team(world.event, valet)


def test_refusals_valets_other_projects_admins_and_oneself(world):
    with pytest.raises(DomainError, match="forbidden"):
        staffdir.set_project_member(world.valets[0], world.event, world.valets[1], False)  # a valet
    elsewhere = make_event(name="Another project")
    outsider = make_staff(world.org, Role.SUPERVISOR, name="Not on this project")
    EventAssignment.objects.create(event=elsewhere, staff=outsider)
    assert _post(login_as(outsider), world.event.id, world.valets[1].id, False).status_code == 404
    with pytest.raises(DomainError, match="forbidden"):
        staffdir.set_project_member(world.supervisor, world.event, world.admin, True)  # admins see every project
    with pytest.raises(DomainError, match="forbidden"):
        staffdir.set_project_member(world.supervisor, world.event, world.supervisor, False)  # would lose the project
    other_org_valet = make_staff(make_event(name="Other org").org, Role.VALET)
    assert _post(login_as(world.supervisor), world.event.id, other_org_valet.id, True).status_code == 404
