"""Transactional outbox: enqueue inside business transactions, send outside them (ADR-0002)."""

import logging
import time
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from core.context import correlated
from core.crypto import decrypt_text, encrypt_text, keyed_hash
from core.wake import wake
from core.worker import STOP
from messaging import hooks
from messaging.catalogue import button_title, isolate_identifiers, render_text, row_description
from messaging.models import Conversation, MessageOutbox
from messaging.transport import (
    OutboundPayload,
    PermanentSendError,
    SessionWindowClosed,
    TransientSendError,
    UnknownSendOutcome,
    get_transport,
)

log = logging.getLogger(__name__)

MAX_ATTEMPTS = 6
# One message is claimed at a time, just before it is sent, so the lease covers a single send (at most
# transport.SEND_TIMEOUT_S) with a wide margin: another worker never takes a message that is still being sent (B05-01).
LEASE = timedelta(seconds=60)
# A pass sends for at most this long, then lets the other steps and the heartbeat run (B05-06); the rest is sent on
# the next pass, which a NOTIFY or the poll interval starts at once.
SEND_BUDGET_S = 10.0
SERVICE_WINDOW = timedelta(hours=24)


def _notify_worker() -> None:
    wake("outbox")


# ADR-0028 and ADR-0031: pointers to the app, nothing more
STAFF_NOTICES = frozenset({"valet.request_alert", "valet.park_alert", "valet.on_duty"})


def enqueue(kind: str, *, staff=None, binding=None, to_phone: str | None = None, template: str, params: dict,
            buttons=(), ticket=None, task=None, dedupe_key: str, language: str | None = None,
            now=None) -> MessageOutbox | None:
    """Call inside the business transaction. `buttons` = [(payload, button_key, key_params?)].

    Staff work in the app (ADR-0011): nothing is queued to a staff member, so no staff action can wait on WhatsApp,
    except the notices of ADR-0028 (an alert or a reply that points to the app; no action is taken on WhatsApp).
    Returns None in that case."""
    from core.context import staff_app

    if staff is not None and staff_app() and kind not in STAFF_NOTICES:
        return None
    now = now or timezone.now()
    lang = language or (binding.language if binding is not None else getattr(staff, "language", "ar"))
    row, created = MessageOutbox.objects.get_or_create(
        dedupe_key=dedupe_key,
        defaults={
            "kind": kind, "staff": staff, "binding": binding, "ticket": ticket, "task": task,
            "to_phone_enc": encrypt_text(to_phone) if to_phone else "",
            "to_phone_hash": keyed_hash(to_phone, "phone") if to_phone else "",
            "template": template, "params": params, "buttons": [list(b) for b in buttons],
            "language": lang, "next_attempt_at": now,
        },
    )
    if created:
        _notify_worker()
    return row


def party_key(*, staff=None, binding=None, phone_hash: str = "") -> str:
    if staff is not None:
        return f"staff:{staff.id}"
    return f"guest:{binding.phone_hash if binding is not None else phone_hash}"


def note_inbound(*, staff=None, binding=None, key: str | None = None, at=None) -> None:
    at = at or timezone.now()
    key = key or party_key(staff=staff, binding=binding)
    conv, _ = Conversation.objects.get_or_create(party_key=key)
    if conv.last_inbound_at is None or conv.last_inbound_at < at:
        conv.last_inbound_at = at
        conv.save(update_fields=["last_inbound_at", "updated_at"])


def choose_mode(row: MessageOutbox, now) -> str:
    key = party_key(staff=row.staff, binding=row.binding, phone_hash=row.to_phone_hash)
    conv = Conversation.objects.filter(party_key=key).first()
    if conv and conv.last_inbound_at and now - conv.last_inbound_at < SERVICE_WINDOW:
        return "session"
    return "template"


def _resolve_params(row: MessageOutbox) -> dict:
    params = dict(row.params)
    code_id = params.pop("__code_id", None)
    if code_id is not None:
        from ops.models import CollectionCode

        code = CollectionCode.objects.get(pk=code_id)
        if not code.delivery_enc:
            raise PermanentSendError("collection code no longer deliverable")
        params["code"] = decrypt_text(code.delivery_enc)
    return params


# Images Meta accepts as a header (JPEG or PNG, 5 MB; read 2026-12-07, to be confirmed on staging). The app's own photos
# are JPEGs well under that; anything else is sent as the text version rather than refused by the provider.
HEADER_IMAGE_TYPES = {"image/jpeg", "image/png"}
HEADER_IMAGE_MAX_BYTES = 5 * 1024 * 1024
TEXT_VERSION = {"guest.parked_photo": "guest.parked"}


def _header_image(photo_id) -> tuple[bytes, str] | None:
    """The photo's bytes, or None when it was deleted, cannot be read or would be refused. Never logs its content."""
    from ops.models import Media
    from ops.services.media import read_private

    photo = Media.objects.filter(pk=photo_id, deleted_at__isnull=True).first()
    if photo is None or photo.content_type not in HEADER_IMAGE_TYPES or photo.size > HEADER_IMAGE_MAX_BYTES:
        return None
    try:
        return read_private(photo.storage_key), photo.content_type
    except Exception:  # noqa: BLE001 - a missing file is sent as the text version, never as a dead message
        log.warning("outbox photo %s unreadable; sending the text version", photo_id)
        return None


def _card_image(row: MessageOutbox) -> tuple[bytes, str] | None:
    """The customer's digital card drawn now from the ticket as it stands (ADR-0023). None when it cannot be drawn:
    the text version goes instead, with its button."""
    from messaging import card
    from ops.services import vehicles

    if not row.ticket_id:
        return None
    ticket = row.ticket
    try:
        data = card.CardData(number=f"#{ticket.display_number:03d}", plate=ticket.vehicle_plate,
                             car=vehicles.described(ticket, row.language), venue=ticket.event.venue.name,
                             language=row.language)
        return card.render(data), "image/jpeg"
    except Exception:  # noqa: BLE001 - never a dead message: the text version carries the number and the button
        log.exception("outbox %s: the digital card could not be drawn; sending the text version", row.id)
        return None


def render(row: MessageOutbox, now) -> OutboundPayload:
    raw = _resolve_params(row)
    photo_id = raw.pop("__photo_id", None)
    with_card = raw.pop("__card", False)
    ui = dict(raw.pop("__ui", None) or {})
    if ui.get("cta_key"):  # the Flow or location button's wording, in the customer's language
        ui["cta"] = button_title(ui.pop("cta_key"), row.language)
    template, image = row.template, None
    if template in TEXT_VERSION:
        if with_card:
            image = _card_image(row)
        else:  # queued before the digital card (ADR-0016): the photo alone
            image = _header_image(photo_id) if photo_id is not None else None
        if image is None:
            template = TEXT_VERSION[template]
    params = isolate_identifiers(raw)
    if row.staff_id:
        to_phone = row.staff.phone_e164
    elif row.binding_id:
        to_phone = decrypt_text(row.binding.phone_enc)
    else:
        to_phone = decrypt_text(row.to_phone_enc)
    buttons = [(b[0], button_title(b[1], row.language, b[2] if len(b) > 2 else None)) for b in row.buttons]
    descriptions = [row_description(b[1], row.language, b[2] if len(b) > 2 else None) for b in row.buttons]
    return OutboundPayload(
        outbox_id=row.id, to_phone=to_phone, mode=choose_mode(row, now), template=template,
        language=row.language, text=render_text(template, row.language, params, _overrides(row)), params=params,
        buttons=buttons, image=image[0] if image else None, image_type=image[1] if image else "",
        descriptions=descriptions if any(descriptions) else [], ui=ui,
    )


def _overrides(row: MessageOutbox) -> dict:
    from ops.services import config, places

    if row.ticket_id:
        return places.template_overrides(row.ticket.event)  # company ← place ← project (ADR-0019)
    if row.staff_id:
        return config.template_overrides(row.staff.org)
    from ops.services.frontdesk import owner_org

    org = owner_org()  # front desk and other replies to a number: the company wording (ADR-0020)
    return config.template_overrides(org) if org is not None else {}


def recover_expired_leases(now) -> int:
    """A send that crashed mid-flight may have reached the provider: never resend blindly (AT-26)."""
    return MessageOutbox.objects.filter(status=MessageOutbox.Status.SENDING, lease_until__lt=now).update(
        status=MessageOutbox.Status.DELIVERY_UNKNOWN, last_error="lease expired during send"
    )


def _backoff(attempts: int) -> timedelta:
    return timedelta(seconds=min(2**attempts, 300))


def _claim_one(now) -> MessageOutbox | None:
    """Claims the next due message just before sending it. Only a claimed message can become DELIVERY_UNKNOWN, so
    messages not yet handed to the provider stay PENDING whatever happens to this pass (B05-05)."""
    with transaction.atomic():
        row = (MessageOutbox.objects.select_for_update(skip_locked=True, no_key=True)
               .filter(status=MessageOutbox.Status.PENDING, next_attempt_at__lte=now)
               .order_by("next_attempt_at", "id").first())
        if row is None:
            return None
        row.status = MessageOutbox.Status.SENDING
        row.lease_until = timezone.now() + LEASE  # from the moment of this send, not the start of the pass
        row.attempts += 1
        row.save(update_fields=["status", "lease_until", "attempts"])
    return row


def _finish(row_id: int, now, claim: int | None = None, **changes) -> MessageOutbox:
    """Records a send's result. `claim` is the attempt number of the claim being finished: a late answer from an
    earlier claim (an operator chose Send again after its lease ran out) never finishes the newer one (B13-04)."""
    with transaction.atomic():
        row = MessageOutbox.objects.select_for_update(no_key=True).get(pk=row_id)
        if claim is not None and row.attempts != claim:
            return row
        late_proof = (row.status == MessageOutbox.Status.DELIVERY_UNKNOWN and changes.get("provider_message_id")
                      and changes.get("status") == MessageOutbox.Status.SENT)
        if row.status != MessageOutbox.Status.SENDING and not late_proof:
            return row  # someone else decided (an operator, or the lease ran out and nothing proves the send)
        for name, value in changes.items():
            setattr(row, name, value)
        row.lease_until = None
        row.save()
        if row.status == MessageOutbox.Status.SENT:
            hooks.on_sent(row)
        elif row.status == MessageOutbox.Status.DEAD:
            hooks.on_failed(row)
    return row


def send_due(now=None, limit: int = 20) -> int:
    """Sends due messages one at a time until none is due, `limit` were handled, the time budget is spent or the
    worker is stopping (checked between messages, never during a send)."""
    now = now or timezone.now()
    recover_expired_leases(now)
    transport = get_transport()
    started, sent = time.monotonic(), 0
    for _ in range(limit):
        if STOP.is_set():
            break
        row = _claim_one(now)
        if row is None:
            break
        with correlated():
            sent += _send_one(row, transport, now)
        if time.monotonic() - started >= SEND_BUDGET_S:
            break
    return sent


def _send_one(row: MessageOutbox, transport, now) -> int:
    def finish(**changes) -> MessageOutbox:  # finishes this claim only (B13-04)
        return _finish(row.id, now, claim=row.attempts, **changes)

    try:
        if not hooks.still_relevant(row):
            finish(status=MessageOutbox.Status.OBSOLETE, failure_class="obsolete",
                    last_error="no longer true when it could be sent")
            return 0
        payload = render(row, now)
    except PermanentSendError as exc:
        finish(status=MessageOutbox.Status.DEAD, failure_class="permanent", last_error=str(exc)[:200])
        return 0
    except Exception as exc:  # noqa: BLE001 — nothing was sent yet, so a bounded retry is safe
        log.exception("outbox row %s failed before sending", row.id)
        dead = row.attempts >= MAX_ATTEMPTS
        finish(status=MessageOutbox.Status.DEAD if dead else MessageOutbox.Status.PENDING,
                next_attempt_at=now + _backoff(row.attempts), failure_class="exhausted" if dead else "",
                last_error=type(exc).__name__[:200])
        return 0
    try:
        result = transport.send(payload)
    except SessionWindowClosed as exc:
        if payload.mode == "template":
            finish(status=MessageOutbox.Status.DEAD, failure_class="permanent", last_error=str(exc)[:200])
            return 0
        # Our record of the 24-hour window was wrong: close it, so the next attempt (now) goes out as a template.
        Conversation.objects.filter(party_key=party_key(staff=row.staff, binding=row.binding,
                                                        phone_hash=row.to_phone_hash)).update(last_inbound_at=None)
        finish(status=MessageOutbox.Status.PENDING, next_attempt_at=now, last_error=str(exc)[:200])
    except TransientSendError as exc:
        # Provider unavailable: keep the message queued (capped backoff) for the retry window rather than a fixed
        # number of attempts, so an outage of minutes or hours does not drop it (ADR-0010).
        if now - row.created_at >= timedelta(seconds=settings.OUTBOX_TRANSIENT_RETRY_WINDOW_S):
            finish(status=MessageOutbox.Status.DEAD, failure_class="exhausted",
                    last_error=str(exc)[:200])
        else:
            finish(status=MessageOutbox.Status.PENDING, next_attempt_at=now + _backoff(row.attempts),
                    last_error=str(exc)[:200])
    except PermanentSendError as exc:
        finish(status=MessageOutbox.Status.DEAD, failure_class="permanent", last_error=str(exc)[:200])
    except UnknownSendOutcome as exc:
        finish(status=MessageOutbox.Status.DELIVERY_UNKNOWN, last_error=str(exc)[:200])
    except Exception as exc:  # noqa: BLE001 — the provider may already have the message: never resend blindly
        log.exception("outbox row %s: unexpected error during send", row.id)
        finish(status=MessageOutbox.Status.DELIVERY_UNKNOWN, last_error=type(exc).__name__[:200])
    else:
        finish(status=MessageOutbox.Status.SENT, sent_at=now, sent_via=payload.mode,
                provider_message_id=result.provider_message_id)
        return 1
    return 0


def supersede(*, task=None, kinds: tuple[str, ...], now=None) -> int:
    """Marks queued (or dead) messages of these kinds for a task as OBSOLETE when the task they describe ends, so a
    long outage never leaves stale offers to be sent or replayed."""
    return MessageOutbox.objects.filter(task=task, kind__in=kinds,
                                        status__in=[MessageOutbox.Status.PENDING, MessageOutbox.Status.DEAD]).update(
        status=MessageOutbox.Status.OBSOLETE, failure_class="obsolete", last_error="superseded")


def replay(outbox_id: int, now=None) -> bool:
    """Operator replay of a DEAD or DELIVERY_UNKNOWN row (the latter may duplicate a message the provider
    already accepted, which is why only an operator may choose it). Idempotent: a re-queued row is not
    re-queued again."""
    now = now or timezone.now()
    with transaction.atomic():
        row = MessageOutbox.objects.select_for_update(no_key=True).get(pk=outbox_id)
        if row.status not in (MessageOutbox.Status.DEAD, MessageOutbox.Status.DELIVERY_UNKNOWN):
            return False
        row.status = MessageOutbox.Status.PENDING
        row.next_attempt_at = now
        row.failure_class = ""
        row.last_error = ""
        row.save(update_fields=["status", "next_attempt_at", "failure_class", "last_error"])
        _notify_worker()
    return True
