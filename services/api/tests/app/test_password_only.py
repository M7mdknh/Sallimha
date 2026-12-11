"""Password-only sign-in for a controlled team (ADR-0018): no second factor, no first-sign-in setup code. An admin
gives each person their password and is the only one who changes it. Synthetic people and numbers only."""

import uuid

import pytest
from django.test import Client

from core.models import AuditEvent
from ops.models import Role
from ops.services import staffdir
from tests.console.conftest import login_as
from tests.factories import make_org, make_staff

PASSWORD = "quiet-harbour-lantern-58"
VALET_PASSWORD = "lantern58"


def post(client, url, data=None):
    return client.post(url, data or {}, format="json", HTTP_IDEMPOTENCY_KEY=uuid.uuid4().hex)


def sign_in(username, password):
    client = Client(enforce_csrf_checks=False)
    return client, client.post("/api/auth/login", {"username": username, "password": password},
                               content_type="application/json")


def _admin_with_password(world):
    admin = world.manager
    staffdir.set_password(admin, admin, PASSWORD)
    admin.refresh_from_db()
    return admin


def test_an_admin_signs_in_with_mobile_and_password_only(world):
    admin = _admin_with_password(world)
    client, response = sign_in(admin.user.username, PASSWORD)
    assert response.status_code == 200 and response.json() == {"ok": True, "role": "ADMIN"}
    assert client.get("/api/staff").status_code == 200  # the session is complete without any second step


def test_the_setup_code_flows_are_gone(world):
    admin = login_as(world.manager)
    assert Client().post("/api/auth/setup", {}, content_type="application/json").status_code == 404
    assert post(admin, f"/api/staff/{world.valets[0].id}/setup-code").status_code == 404


def test_an_admin_adds_a_valet_with_a_password_and_the_valet_signs_in(world):
    admin = login_as(world.manager)
    response = post(admin, "/api/staff", {"full_name": "Synthetic Valet", "phone": "0551230099", "role": "VALET",
                                          "password": VALET_PASSWORD})
    assert response.status_code == 200, response.json()
    _client, signed_in = sign_in("+966551230099", VALET_PASSWORD)
    assert signed_in.status_code == 200 and signed_in.json()["role"] == "VALET"
    created = AuditEvent.objects.get(action="staff.create", entity_id=response.json()["id"])
    assert VALET_PASSWORD not in str(created.summary)


def test_adding_a_person_needs_a_password_that_passes_the_rules(world):
    admin = login_as(world.manager)
    base = {"full_name": "Synthetic Valet", "phone": "0551230098", "role": "VALET"}
    assert post(admin, "/api/staff", base).status_code == 400
    weak = post(admin, "/api/staff", {**base, "password": "123"})
    assert weak.status_code == 409 and weak.json()["code"] == "weak_password"
    supervisor = post(admin, "/api/staff", {**base, "role": "SUPERVISOR", "password": VALET_PASSWORD})
    assert supervisor.status_code == 409 and supervisor.json()["code"] == "weak_password"  # 12+ above valet


def test_an_admin_changes_a_valets_password_and_their_sessions_end(world):
    admin = login_as(world.manager)
    valet = world.valets[0]
    staffdir.set_password(world.manager, valet, VALET_PASSWORD)
    valet.refresh_from_db()
    valet_client, _ = sign_in(valet.user.username, VALET_PASSWORD)
    assert valet_client.get("/api/valet/work").status_code != 403

    response = post(admin, f"/api/staff/{valet.id}/password", {"password": "harbour77"})
    assert response.status_code == 200
    assert valet_client.get("/api/valet/work").status_code == 403  # signed out everywhere
    assert sign_in(valet.user.username, VALET_PASSWORD)[1].status_code == 400
    assert sign_in(valet.user.username, "harbour77")[1].status_code == 200
    records = AuditEvent.objects.filter(action="staff.password_set", entity_id=valet.id)
    assert records.count() == 2 and all("harbour77" not in str(r.summary) for r in records)


def test_an_admin_changes_their_own_password_and_stays_signed_in(world):
    admin_staff = _admin_with_password(world)
    client, _ = sign_in(admin_staff.user.username, PASSWORD)
    csrf_free = client.post(f"/api/staff/{admin_staff.id}/password", {"password": "new-harbour-lantern-99"},
                            content_type="application/json", HTTP_IDEMPOTENCY_KEY=uuid.uuid4().hex)
    assert csrf_free.status_code == 200
    assert client.get("/api/staff").status_code == 200
    assert sign_in(admin_staff.user.username, "new-harbour-lantern-99")[1].status_code == 200


@pytest.mark.parametrize("role", [Role.SUPERVISOR, Role.VALET])
def test_only_admins_set_passwords(world, role):
    actor = world.supervisor if role == Role.SUPERVISOR else world.valets[1]
    client = login_as(actor)
    assert post(client, f"/api/staff/{world.valets[0].id}/password", {"password": "harbour77"}).status_code == 403


def test_an_admin_cannot_set_a_password_in_another_organisation(world):
    stranger = make_staff(make_org("Other synthetic org"), Role.VALET, name="Elsewhere")
    client = login_as(world.manager)
    assert post(client, f"/api/staff/{stranger.id}/password", {"password": "harbour77"}).status_code == 404


def test_a_deactivated_person_cannot_be_given_a_password(world):
    valet = world.valets[0]
    staffdir.deactivate(world.manager, valet, "left the team")
    client = login_as(world.manager)
    response = post(client, f"/api/staff/{valet.id}/password", {"password": "harbour77"})
    assert response.status_code == 409 and response.json()["code"] == "staff_disabled"


def test_the_password_never_reaches_the_stored_request_fingerprint(world):
    """The replay record keeps a hash of the request; an unsalted hash of a short password could be guessed offline."""
    import hashlib
    import json

    from core.models import IdempotencyRecord

    admin = login_as(world.manager)
    body = {"full_name": "Synthetic Valet", "phone": "0551230097", "role": "VALET", "password": VALET_PASSWORD}
    assert post(admin, "/api/staff", body).status_code == 200
    stored = IdempotencyRecord.objects.filter(scope__endswith="/api/staff").latest("id").fingerprint
    with_password = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    assert stored and stored != with_password
    without = {k: v for k, v in body.items() if k != "password"}
    assert stored == hashlib.sha256(json.dumps(without, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
