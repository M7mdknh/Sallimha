"""A valet fixes their own mistakes during registration (ADR-0014): the car's details until parking is recorded; the
customer's number and message language, or starting over, until Start parking (while the customer still has the car
and keys). A corrected number revokes the old ticket link exactly as a supervisor's correction does. Customer
messages are SIMULATED."""

import pytest

from core.crypto import decrypt_text
from messaging.models import MessageOutbox
from ops.models import ActionToken, Task, Ticket
from tests.app.test_valet_api import photo, post, register, toyota_camry_white, work
from tests.console.conftest import login_as
from tests.factories import open_shift


@pytest.fixture
def ops(world):
    for v in world.valets:
        open_shift(world.event, v, world.supervisor)
    return world


def to_photos_done(client, ticket_id):
    for _ in range(4):
        assert photo(client, ticket_id).status_code == 200


def test_the_valet_corrects_the_plate_and_description_while_registering(ops):
    app = login_as(ops.valets[0])
    ticket_id = register(app, vehicle="ABC 1234")
    response = post(app, f"/api/valet/tickets/{ticket_id}/vehicle",
                    {"plate_kind": "SAUDI", "plate_letters": "ا ب ح", "plate_digits": "1243",
                     **toyota_camry_white(), "colour": "grey"})
    assert response.status_code == 200, response.content
    ticket = Ticket.objects.get(pk=ticket_id)
    assert (ticket.vehicle_plate, ticket.plate_key, ticket.vehicle_description) == \
        ("ا ب ح ١٢٤٣ | J B A 1243", "JBA1243", "تويوتا Camry رمادي")  # both rows (ADR-0026)
    assert work(app)["intake"]["ticket"]["vehicle"] == "ا ب ح ١٢٤٣ | J B A 1243 تويوتا Camry رمادي"


def test_a_corrected_plate_that_matches_another_active_car_asks_first(ops):
    other = login_as(ops.valets[1])
    register(other, phone="+966501234002", vehicle="KSA 1111")
    app = login_as(ops.valets[0])
    ticket_id = register(app, vehicle="ABC 1234")
    body = {"plate_kind": "OTHER", "plate_text": "KSA 1111", **toyota_camry_white()}
    response = post(app, f"/api/valet/tickets/{ticket_id}/vehicle", body)
    assert response.status_code == 409 and response.json()["code"] == "possible_duplicate"
    assert Ticket.objects.get(pk=ticket_id).plate_key != "KSA1111"  # nothing changed
    assert post(app, f"/api/valet/tickets/{ticket_id}/vehicle", {**body, "confirm_duplicate": True}).status_code == 200


def test_once_parking_is_recorded_the_car_details_go_through_the_supervisor(ops):
    from tests.app.test_valet_api import park

    app = login_as(ops.valets[0])
    ticket_id = register(app)
    park(app, ticket_id)
    response = post(app, f"/api/valet/tickets/{ticket_id}/vehicle", {"plate_kind": "OTHER", "plate_text": "X 1"})
    assert response.status_code == 404  # no longer the valet's registration


def test_another_valet_cannot_correct_or_cancel_a_registration(ops):
    app = login_as(ops.valets[0])
    ticket_id = register(app)
    stranger = login_as(ops.valets[1])
    assert post(stranger, f"/api/valet/tickets/{ticket_id}/vehicle",
                {"plate_kind": "OTHER", "plate_text": "X 1"}).status_code == 404
    assert post(stranger, f"/api/valet/tickets/{ticket_id}/phone", {"guest_phone": "0501234999"}).status_code == 404
    assert post(stranger, f"/api/valet/tickets/{ticket_id}/start-over",
                {"reason": "mistake", "guest_has_vehicle_and_keys": True}).status_code == 404


def test_a_corrected_number_revokes_the_old_ticket_link_and_sends_a_new_ticket(ops):
    app = login_as(ops.valets[0])
    ticket_id = register(app, phone="+966501234001")
    ticket = Ticket.objects.get(pk=ticket_id)
    old = ticket.bindings.get()
    response = post(app, f"/api/valet/tickets/{ticket_id}/phone", {"guest_phone": "0501234009", "language": "en"})
    assert response.status_code == 200, response.content
    old.refresh_from_db()
    assert old.revoked_at is not None
    assert not ActionToken.objects.filter(binding=old, revoked_at__isnull=True, used_at__isnull=True).exists()
    new = ticket.bindings.get(revoked_at__isnull=True)
    assert (decrypt_text(new.phone_enc), new.language) == ("+966501234009", "en")
    assert MessageOutbox.objects.filter(binding=new, kind="guest.ticket").exists()
    ticket.refresh_from_db()
    assert ticket.contact_state == Ticket.Contact.UNCONFIRMED  # a fresh send, not a supervisor's question


def test_a_malformed_corrected_number_is_refused_and_changes_nothing(ops):
    app = login_as(ops.valets[0])
    ticket_id = register(app)
    response = post(app, f"/api/valet/tickets/{ticket_id}/phone", {"guest_phone": "05012"})
    assert response.status_code == 409 and response.json()["code"] == "phone_too_short"
    assert Ticket.objects.get(pk=ticket_id).bindings.filter(revoked_at__isnull=True).count() == 1


def test_after_start_parking_the_number_is_corrected_only_by_the_supervisor(ops):
    app = login_as(ops.valets[0])
    ticket_id = register(app)
    to_photos_done(app, ticket_id)
    assert post(app, f"/api/valet/tickets/{ticket_id}/start-parking").status_code == 200
    response = post(app, f"/api/valet/tickets/{ticket_id}/phone", {"guest_phone": "0501234009"})
    assert response.status_code == 409 and response.json()["code"] == "parking_started"


def test_start_over_cancels_the_sent_ticket_and_frees_the_valet_to_register_again(ops):
    app = login_as(ops.valets[0])
    ticket_id = register(app)
    to_photos_done(app, ticket_id)
    response = post(app, f"/api/valet/tickets/{ticket_id}/start-over",
                    {"reason": "mistake", "guest_has_vehicle_and_keys": True})
    assert response.status_code == 200, response.content
    ticket = Ticket.objects.get(pk=ticket_id)
    assert ticket.state == Ticket.State.CANCELLED and ticket.cancel_reason == "mistake"
    assert MessageOutbox.objects.filter(ticket=ticket, kind="guest.cancelled").exists()
    assert not Task.objects.filter(ticket=ticket, status__in=["RESERVED", "OFFERED", "ACCEPTED"]).exists()
    assert work(app)["intake"] is None
    register(app, vehicle="ABC 1235")  # straight back to stage 1


@pytest.mark.parametrize("body, code", [
    ({"reason": "mistake", "guest_has_vehicle_and_keys": False}, "confirmation_required"),
    ({"reason": "lost", "guest_has_vehicle_and_keys": True}, "invalid_input"),
])
def test_start_over_needs_a_listed_reason_and_the_car_and_keys_back(ops, body, code):
    app = login_as(ops.valets[0])
    ticket_id = register(app)
    response = post(app, f"/api/valet/tickets/{ticket_id}/start-over", body)
    assert response.status_code in (400, 409) and response.json()["code"] == code
    assert Ticket.objects.get(pk=ticket_id).state == Ticket.State.RECEIVED


def test_start_over_is_refused_once_parking_has_started(ops):
    app = login_as(ops.valets[0])
    ticket_id = register(app)
    to_photos_done(app, ticket_id)
    assert post(app, f"/api/valet/tickets/{ticket_id}/start-parking").status_code == 200
    response = post(app, f"/api/valet/tickets/{ticket_id}/start-over",
                    {"reason": "mistake", "guest_has_vehicle_and_keys": True})
    assert response.status_code == 409 and response.json()["code"] == "parking_started"


def test_the_registration_shows_the_car_as_entered_so_a_correction_starts_from_it(ops):
    app = login_as(ops.valets[0])
    car = toyota_camry_white()
    response = post(app, "/api/valet/intake", {"guest_phone": "0501234567", "card_number": 41, "plate_kind": "SAUDI",
                                               "plate_letters": "ا ب ح", "plate_digits": "1234", **car})
    assert response.status_code == 200, response.content
    entry = work(app)["intake"]["ticket"]["entry"]
    assert entry == {"plate_kind": "SAUDI", "plate_letters": "ا ب ح", "plate_digits": "1234", "plate_text": "",
                     "vehicle_description": "تويوتا Camry أبيض", "plate_missing_reason": "", "language": "ar",
                     "make_id": car["make_id"], "make_other": "", "model_id": car["model_id"], "model_other": "",
                     "colour": "white"}


def test_the_supervisor_correction_refuses_a_valet_and_the_valet_correction_refuses_anyone_else(ops):
    """Security review follow-up (19 Nov): correct_guest_phone starts with the supervisor check, so a valet can never
    reach the reissue through it; correct_phone_while_registering accepts only the valet who owns the live
    registration, and only before Start parking."""
    from core.errors import DomainError
    from ops.services import retrieval

    ticket_id = register(login_as(ops.valets[0]))
    ticket = Ticket.objects.get(pk=ticket_id)
    with pytest.raises(DomainError) as err:
        retrieval.correct_guest_phone(ops.valets[0], ticket, "0501234009", "typo")
    assert err.value.code == "forbidden"
    for outsider in (ops.valets[1], ops.supervisor):
        with pytest.raises(DomainError) as err:
            retrieval.correct_phone_while_registering(outsider, ticket, "0501234009")
        assert err.value.code == "not_intake_owner"
    assert ticket.bindings.filter(revoked_at__isnull=True).count() == 1  # nothing changed
