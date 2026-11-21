"""Every ticket command refuses a ticket from another organisation or from an operation the supervisor is not on,
before it reads the body or changes anything (B09-13): scope is enforced server-side on every object lookup."""

import re
import uuid
from pathlib import Path

import pytest

from core.models import AuditEvent
from ops.models import Role
from tests.console.conftest import login_as
from tests.factories import make_event, make_staff, open_shift
from tests.ops.intake_helpers import park

ROUTES = re.findall(r'path\("tickets/<int:ticket_id>/([a-z-]+)"', (Path(__file__).parents[2] / "console" / "urls.py")
                    .read_text())


def test_the_route_list_is_complete():
    assert len(ROUTES) >= 28 and "assisted-handover" in ROUTES and "release-carryover" in ROUTES


@pytest.mark.parametrize("command", ROUTES)
def test_a_ticket_outside_the_actors_scope_is_not_found(world, command):
    open_shift(world.event, world.valets[0], world.supervisor)
    own_ticket = park(world.valets[0], world.event)
    other_org = make_event(name="Another company's night")  # a new venue, so a new organisation
    other_admin = make_staff(other_org.org, Role.ADMIN)
    stranger_supervisor = make_staff(world.org, Role.SUPERVISOR)  # same organisation, not on this operation
    audits = AuditEvent.objects.count()
    for actor in (other_admin, stranger_supervisor):
        response = login_as(actor).post(f"/api/tickets/{own_ticket.id}/{command}", {},
                                        format="multipart" if command == "relay-intake-photo" else "json",
                                        HTTP_IDEMPOTENCY_KEY=uuid.uuid4().hex)
        assert response.status_code == 404, (command, actor.role, response.status_code)
    assert AuditEvent.objects.count() == audits  # nothing was done
