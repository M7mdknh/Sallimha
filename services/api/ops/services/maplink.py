"""Coordinates from a Google Maps link (ADR-0027). A full link carries them; a share link from the app
(maps.app.goo.gl/…) is a redirect to one, so the server reads the redirect's Location header, without following it
and without any Google API, key or cost.

Only Google's short-link hosts are ever requested (no server-side request to an address the admin typed), over
HTTPS, with a short timeout and no body read. A consent page in between (EU-hosted servers) carries the real address in
its `continue` parameter, which is read, never requested."""

import http.client
import re
from urllib.parse import parse_qs, urljoin, urlsplit

from core.errors import DomainError

SHORT_HOSTS = {"maps.app.goo.gl", "goo.gl"}
GOOGLE_HOST = re.compile(r"^((www|maps)\.)?google\.[a-z.]{2,8}$")
MAX_HOPS = 4
TIMEOUT_S = 5
# The place's own pin first (!3d…!4d…), then a query, then the view's centre (@…), then plain "lat, lng".
PATTERNS = [
    re.compile(r"!3d(-?\d{1,2}\.\d+)!4d(-?\d{1,3}\.\d+)"),
    re.compile(r"[?&](?:q|query|ll|destination)=(-?\d{1,2}\.\d+)(?:,|%2C)\s*(-?\d{1,3}\.\d+)", re.IGNORECASE),
    re.compile(r"@(-?\d{1,2}\.\d+),\s*(-?\d{1,3}\.\d+)"),
    re.compile(r"^\s*(-?\d{1,2}\.\d+)\s*[,،]\s*(-?\d{1,3}\.\d+)\s*$"),
]


def pin_from_text(text: str) -> tuple[float, float] | None:
    for pattern in PATTERNS:
        m = pattern.search(text or "")
        if m:
            lat, lng = float(m.group(1)), float(m.group(2))
            if abs(lat) <= 90 and abs(lng) <= 180:
                return round(lat, 6), round(lng, 6)
    return None


def _location(url: str) -> str:
    """One request to a short-link host; the Location header only. Redirects are never followed here."""
    parts = urlsplit(url)
    path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
    connection = http.client.HTTPSConnection(parts.hostname, timeout=TIMEOUT_S)
    try:
        connection.request("GET", path, headers={"User-Agent": "Mozilla/5.0 (Sallimhum map link check)"})
        response = connection.getresponse()
        return response.getheader("Location") or ""
    except (OSError, http.client.HTTPException):
        raise DomainError("map_link_unresolved") from None
    finally:
        connection.close()


def resolve(link: str, *, fetch=None) -> tuple[float, float]:
    """(lat, lng) for a Google Maps link, full or shared from the app. `map_link_invalid` for anything that is not
    one; `map_link_unresolved` when it cannot be read (the admin then opens it and copies the full address)."""
    fetch = fetch or _location
    current = (link or "").strip()
    for hop in range(MAX_HOPS):
        if hop:  # after a redirect: only Google's own addresses are read
            host = (urlsplit(current).hostname or "").lower()
            if not (GOOGLE_HOST.match(host) or host in SHORT_HOSTS or host == "consent.google.com"):
                raise DomainError("map_link_invalid")
        pin = pin_from_text(current)
        if pin:
            return pin
        parts = urlsplit(current)
        if parts.scheme != "https" or not parts.hostname:
            raise DomainError("map_link_invalid")
        host = parts.hostname.lower()
        if host == "consent.google.com":
            current = parse_qs(parts.query).get("continue", [""])[0]
            continue
        if host not in SHORT_HOSTS or (host == "goo.gl" and not parts.path.startswith("/maps")):
            raise DomainError("map_link_invalid" if "google" not in host else "map_link_unresolved")
        location = fetch(current)
        if not location:
            raise DomainError("map_link_unresolved")
        current = urljoin(current, location)
    raise DomainError("map_link_unresolved")
