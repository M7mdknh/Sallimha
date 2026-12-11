"""Parse WhatsApp Cloud API webhook payloads (shapes verified in docs/11)."""

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime


@dataclass(frozen=True)
class Inbound:
    event_key: str
    kind: str  # message | status
    provider_message_id: str
    timestamp: datetime
    from_phone: str | None = None
    from_user_id: str | None = None
    msg_type: str = ""
    text: str | None = None
    button_payload: str | None = None
    media_id: str | None = None
    media_mime: str | None = None
    context_id: str | None = None
    status: str | None = None
    recipient_phone: str | None = None
    errors: list = field(default_factory=list)
    location: dict | None = None  # a shared pin: latitude, longitude and, when WhatsApp sends them, name and address
    flow_data: dict | None = None  # a completed WhatsApp Flow form (interactive nfm_reply), already decoded


def _ts(value) -> datetime:
    return datetime.fromtimestamp(int(value), tz=UTC)


def _phone(raw: str | None) -> str | None:
    if not raw:
        return None
    return raw if raw.startswith("+") else f"+{raw}"


def _message(m: dict) -> Inbound:
    msg_type = m.get("type", "")
    text = button = media_id = media_mime = location = flow_data = None
    if msg_type == "text":
        text = (m.get("text") or {}).get("body")
    elif msg_type == "button":
        button = (m.get("button") or {}).get("payload")
    elif msg_type == "interactive":
        interactive = m.get("interactive") or {}
        reply = interactive.get("button_reply") or interactive.get("list_reply") or {}
        button = reply.get("id")
        if interactive.get("type") == "nfm_reply":
            flow_data = _flow_response(interactive.get("nfm_reply") or {})
    elif msg_type == "location":
        location = _location(m.get("location") or {})
    elif msg_type == "image":
        image = m.get("image") or {}
        media_id, media_mime = image.get("id"), image.get("mime_type")
    return Inbound(
        event_key=f"msg:{m['id']}",
        kind="message",
        provider_message_id=m["id"],
        timestamp=_ts(m.get("timestamp", 0)),
        from_phone=_phone(m.get("from")),
        from_user_id=m.get("from_user_id"),
        msg_type=msg_type,
        text=text,
        button_payload=button,
        media_id=media_id,
        media_mime=media_mime,
        context_id=(m.get("context") or {}).get("id"),
        location=location,
        flow_data=flow_data,
    )


def _flow_response(reply: dict) -> dict:
    """Meta sends the form's answers as a JSON string (Flows "receive flow response", read 2026-12-11). Anything that is
    not a JSON object becomes an empty form, which the front desk treats as incomplete."""
    try:
        data = json.loads(reply.get("response_json") or "{}")
    except (TypeError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _location(raw: dict) -> dict | None:
    """Only a pin with numeric coordinates in range counts; name and address are optional (a dropped pin has none)."""
    try:
        lat, lng = float(raw["latitude"]), float(raw["longitude"])
    except (KeyError, TypeError, ValueError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return None
    return {"latitude": lat, "longitude": lng, "name": str(raw.get("name") or "")[:160],
            "address": str(raw.get("address") or "")[:300]}


def _status(s: dict) -> Inbound:
    return Inbound(
        event_key=f"st:{s['id']}:{s['status']}:{s.get('timestamp', 0)}",
        kind="status",
        provider_message_id=s["id"],
        timestamp=_ts(s.get("timestamp", 0)),
        status=s["status"],
        recipient_phone=_phone(s.get("recipient_id")),
        errors=s.get("errors") or [],
    )


def _echo(m: dict) -> Inbound:
    """A message the business sent from the WhatsApp Business app on our number (coexistence, ADR-0020;
    Meta smb_message_echoes reference, read 2026-12-11). Text only is kept; other types are noted as such."""
    msg_type = m.get("type", "")
    return Inbound(
        event_key=f"echo:{m['id']}",
        kind="echo",
        provider_message_id=m["id"],
        timestamp=_ts(m.get("timestamp", 0)),
        recipient_phone=_phone(m.get("to")),
        msg_type=msg_type,
        text=(m.get("text") or {}).get("body") if msg_type == "text" else f"[{msg_type}]",
    )


def parse_inbound(payload: dict) -> list[Inbound]:
    items: list[Inbound] = []
    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            value = change.get("value") or {}
            items.extend(_echo(m) for m in value.get("message_echoes") or [] if m.get("id"))
            items.extend(_message(m) for m in value.get("messages") or [] if m.get("id"))
            items.extend(_status(s) for s in value.get("statuses") or [] if s.get("id") and s.get("status"))
    return items


def inbound_from_row(row) -> Inbound:
    """Rebuild an Inbound from a stored inbox row (payload holds the single item)."""
    data = dict(row.payload)
    data["timestamp"] = datetime.fromisoformat(data["timestamp"])
    return Inbound(**data)
