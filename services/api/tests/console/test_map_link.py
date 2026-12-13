"""Coordinates from a Google Maps link (ADR-0027). No network: the short-link request is replaced in every test."""

import uuid

import pytest

from core.errors import DomainError
from ops.services import maplink
from tests.console.conftest import login_as

PLACE = "https://www.google.com/maps/place/Hall/@24.4600,39.6000,17z/data=!3m1!4b1!4m6!3m5!1s0x1:0x2!8m2!3d24.4686804!4d39.6111621"


def test_a_full_link_gives_the_places_own_pin_not_the_view_centre():
    assert maplink.resolve(PLACE, fetch=lambda url: pytest.fail("no request for a full link")) == (24.46868, 39.611162)
    assert maplink.resolve("https://maps.google.com/?q=24.5,39.6", fetch=None) == (24.5, 39.6)
    assert maplink.resolve("24.5، 39.6", fetch=None) == (24.5, 39.6)


def test_a_share_link_is_read_from_its_redirect_without_following_it():
    asked = []

    def fetch(url):
        asked.append(url)
        return PLACE

    assert maplink.resolve("https://maps.app.goo.gl/AbCdEf123", fetch=fetch) == (24.46868, 39.611162)
    assert asked == ["https://maps.app.goo.gl/AbCdEf123"]  # one request, to Google's short-link host only


def test_a_consent_page_in_between_is_read_not_requested():
    from urllib.parse import quote

    consent = f"https://consent.google.com/ml?continue={quote(PLACE, safe='')}&gl=DE"
    assert maplink.resolve("https://maps.app.goo.gl/X", fetch=lambda url: consent) == (24.46868, 39.611162)


@pytest.mark.parametrize("link,code", [
    ("http://maps.app.goo.gl/X", "map_link_invalid"),                 # not HTTPS
    ("https://example.com/maps?x=1", "map_link_invalid"),             # never a request to another host
    ("https://169.254.169.254/latest/meta-data", "map_link_invalid"),
    ("https://goo.gl/notmaps", "map_link_invalid"),
    ("https://www.google.com/maps/place/Hall", "map_link_unresolved"),  # no coordinates in it
    ("not a link", "map_link_invalid"),
])
def test_anything_else_is_refused_without_a_request(link, code):
    with pytest.raises(DomainError, match=code):
        maplink.resolve(link, fetch=lambda url: pytest.fail(f"no request for {url}"))


def test_a_redirect_to_another_host_is_not_followed():
    with pytest.raises(DomainError, match="map_link_invalid"):
        maplink.resolve("https://maps.app.goo.gl/X", fetch=lambda url: "https://evil.example/@1.0,2.0")  # never read


def test_the_endpoint_is_for_admins(world, monkeypatch):
    monkeypatch.setattr(maplink, "_location", lambda url: PLACE)
    body = {"url": "https://maps.app.goo.gl/AbC"}
    admin = login_as(world.admin).post("/api/maps/resolve", body, content_type="application/json",
                                       HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
    assert admin.status_code == 200 and admin.json() == {"lat": 24.46868, "lng": 39.611162}
    refused = login_as(world.supervisor).post("/api/maps/resolve", body, content_type="application/json")
    assert refused.status_code in (403, 404)
