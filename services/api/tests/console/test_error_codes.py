"""DRF's own refusals carry the `code` the contract promises (B04-03), so the app can tell a session that ended from a
refusal: signed out, session ended, not permitted, CSRF failed, idempotency key missing."""

import pytest
from django.test import Client

from ops.models import Staff
from tests.console.conftest import login_as


@pytest.mark.django_db
def test_nobody_signed_in_is_told_so():
    response = Client().get("/api/events/")
    assert (response.status_code, response.json()["code"]) == (403, "not_signed_in")
    assert response.json()["detail"]  # the human text stays


def test_a_session_that_ended_is_told_so(world):
    client = login_as(world.supervisor)
    Staff.objects.filter(pk=world.supervisor.pk).update(session_epoch=world.supervisor.session_epoch + 1)
    response = client.get("/api/events/")
    assert (response.status_code, response.json()["code"]) == (403, "session_ended")


def test_a_valet_on_a_console_endpoint_is_not_permitted(world):
    response = login_as(world.valets[0]).get("/api/events/")
    assert (response.status_code, response.json()["code"]) == (403, "not_permitted")


def test_a_command_without_an_idempotency_key_is_named(world):
    response = login_as(world.supervisor).post(f"/api/events/{world.event.id}/close", {},
                                               content_type="application/json")
    assert (response.status_code, response.json()["code"]) == (428, "idempotency_key_required")


@pytest.mark.django_db
def test_sign_in_without_the_csrf_cookie_is_named():
    response = Client(enforce_csrf_checks=True).post("/api/auth/login", {"username": "x", "password": "y"},
                                                     content_type="application/json")
    assert (response.status_code, response.json()["code"]) == (403, "csrf_failed")


def test_something_outside_your_scope_is_named_not_found(world):
    """B13-02: a 404 carried the code `generic`, so the app said "could not be completed"."""
    import uuid

    response = login_as(world.supervisor).post("/api/tickets/999999/cancel", {}, content_type="application/json",
                                               HTTP_IDEMPOTENCY_KEY=uuid.uuid4().hex)
    assert (response.status_code, response.json()["code"]) == (404, "not_found")
