"""The car's make, model and colour come from a list (ADR-0015), so they are not mistyped. A make is required, from the
list or typed when it is missing; a model must belong to its make; the colour comes from a fixed list. The server
composes the description in the valet's language."""

import uuid

import pytest

from ops.models import Ticket, VehicleMake, VehicleModel
from tests.console.conftest import login_as
from tests.factories import next_card, open_shift


@pytest.fixture
def ops(world):
    from ops.services.vehicles import ensure_catalogue

    ensure_catalogue()
    for v in world.valets:
        open_shift(world.event, v, world.supervisor)
    return world


def make(name):
    return VehicleMake.objects.get(name_en=name)


def model(make_name, name):
    return VehicleModel.objects.get(make__name_en=make_name, name=name)


def register(client, **car):
    body = {"guest_phone": "0501234567", "card_number": next_card(), "plate_kind": "OTHER", "plate_text": "CAT 1001",
            **car}
    return client.post("/api/valet/intake", body, format="json", HTTP_IDEMPOTENCY_KEY=uuid.uuid4().hex)


def test_the_catalogue_has_saudi_market_makes_in_arabic_and_their_models(ops):
    data = login_as(ops.valets[0]).get("/api/vehicles/catalogue").json()
    makes = {m["en"]: m for m in data["makes"]}
    assert makes["Toyota"]["ar"] == "تويوتا" and "Camry" in [x["name"] for x in makes["Toyota"]["models"]]
    assert makes["Changan"]["ar"] == "شانجان" and "CS75 Plus" in [x["name"] for x in makes["Changan"]["models"]]
    assert "جمس" in makes["GMC"]["aliases"]
    assert {"code": "white", "ar": "أبيض", "en": "White"} in data["colours"]


def test_the_catalogue_is_for_signed_in_staff_only(ops, client):
    """Read by the app only once someone is signed in."""
    assert client.get("/api/vehicles/catalogue").status_code == 403


def test_a_car_from_the_list_is_stored_and_described_in_the_valets_language(ops):
    app = login_as(ops.valets[0])
    toyota, camry = make("Toyota"), model("Toyota", "Camry")
    arabic = register(app, make_id=toyota.id, model_id=camry.id, colour="white", display_language="ar")
    assert arabic.status_code == 200, arabic.content
    ticket = Ticket.objects.get(pk=arabic.json()["id"])
    assert (ticket.vehicle_make, ticket.vehicle_model, ticket.vehicle_colour) == ("Toyota", "Camry", "white")
    assert ticket.vehicle_description == "تويوتا Camry أبيض"
    english = register(login_as(ops.valets[1]), guest_phone="0501234568", plate_text="CAT 1002", make_id=toyota.id,
                       model_id=camry.id, colour="black", display_language="en")
    assert Ticket.objects.get(pk=english.json()["id"]).vehicle_description == "Toyota Camry Black"


def test_a_make_is_required(ops):
    response = register(login_as(ops.valets[0]), vehicle_description="كامري بيضاء")
    assert response.status_code == 409 and response.json()["code"] == "vehicle_make_required"
    assert not Ticket.objects.exists()


def test_a_model_must_belong_to_its_make(ops):
    response = register(login_as(ops.valets[0]), make_id=make("Toyota").id, model_id=model("Nissan", "Patrol").id)
    assert response.status_code == 409 and response.json()["code"] == "vehicle_model_invalid"


def test_a_missing_make_or_model_can_be_typed(ops):
    response = register(login_as(ops.valets[0]), make_other="Rox", model_other="01", colour="grey",
                        display_language="en")
    assert response.status_code == 200, response.content
    ticket = Ticket.objects.get(pk=response.json()["id"])
    assert (ticket.vehicle_make, ticket.vehicle_model, ticket.vehicle_description) == ("Rox", "01", "Rox 01 Grey")
    typed_model = register(login_as(ops.valets[1]), guest_phone="0501234568", plate_text="CAT 1002",
                           make_id=make("Toyota").id, model_other="Land Cruiser 300 GR")
    assert Ticket.objects.get(pk=typed_model.json()["id"]).vehicle_model == "Land Cruiser 300 GR"


def test_an_unknown_colour_is_refused(ops):
    response = register(login_as(ops.valets[0]), make_id=make("Toyota").id, colour="sparkly")
    assert response.status_code == 400 and response.json()["code"] == "invalid_input"


def test_the_registration_returns_the_car_as_picked_so_a_correction_starts_from_it(ops):
    app = login_as(ops.valets[0])
    toyota, camry = make("Toyota"), model("Toyota", "Camry")
    register(app, make_id=toyota.id, model_id=camry.id, colour="white")
    entry = app.get("/api/valet/work").json()["intake"]["ticket"]["entry"]
    assert (entry["make_id"], entry["model_id"], entry["colour"]) == (toyota.id, camry.id, "white")
    assert (entry["make_other"], entry["model_other"]) == ("", "")


def test_correcting_the_car_uses_the_same_list(ops):
    app = login_as(ops.valets[0])
    ticket_id = register(app, make_id=make("Toyota").id, model_id=model("Toyota", "Camry").id).json()["id"]
    response = app.post(f"/api/valet/tickets/{ticket_id}/vehicle",
                        {"plate_kind": "OTHER", "plate_text": "CAT 1001", "make_id": make("Lexus").id,
                         "model_id": model("Lexus", "ES").id, "colour": "silver", "display_language": "ar"},
                        format="json", HTTP_IDEMPOTENCY_KEY=uuid.uuid4().hex)
    assert response.status_code == 200, response.content
    ticket = Ticket.objects.get(pk=ticket_id)
    assert (ticket.vehicle_make, ticket.vehicle_model, ticket.vehicle_description) == ("Lexus", "ES", "لكزس ES فضي")


def test_the_catalogue_is_reloaded_after_a_reset(db):
    from ops.services.vehicles import ensure_catalogue

    VehicleMake.objects.all().delete()
    assert ensure_catalogue() == 101 and ensure_catalogue() == 0
    assert VehicleModel.objects.filter(make__name_en="Jetour", name="T2").exists()
