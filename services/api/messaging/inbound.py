"""Inbox processing, one worker at a time (advisory lock), in id order. A message that keeps failing waits for its
retry while later ones go ahead, so order holds only between messages that succeed first time.

The lock is transaction-level and taken again for each message (ADR-0017): a session-level lock does not survive a
transaction-mode pooler, where the lock and its unlock can run on different server connections."""

import logging
from datetime import timedelta

from django.db import connection, transaction
from django.utils import timezone

from core.context import correlated
from messaging.models import WebhookInbox
from messaging.parse import Inbound, inbound_from_row
from messaging.status import apply_status

log = logging.getLogger(__name__)
# About 13 minutes of retries (2 s doubling to a 5-minute cap), so a short lock or database problem does not use up
# every attempt; after that the message is DEAD, the event of the sender's ticket is alerted, and the technical owner
# can replay it (`manage.py inbox_dead`). Meta never redelivers a webhook we acknowledged (B05-02).
MAX_ATTEMPTS = 10
_INBOX_LOCK = (4243, 0)


def backoff(attempts: int) -> timedelta:
    return timedelta(seconds=min(2**attempts, 300))


def _alert_dead(row: WebhookInbox, inb: Inbound) -> None:
    """A customer's message nobody will process: alert the event of every active ticket the sender holds. The alert
    carries the inbox id only, never the number or the text."""
    if inb.kind != "message":
        log.error("inbox item %s (%s) is dead after %s attempts", row.id, inb.kind, row.attempts)
        return
    from ops.services.alerts import raise_alert
    from ops.services.guest_identity import bindings_for_sender

    bindings = list(bindings_for_sender(inb))
    for binding in bindings:
        raise_alert(binding.ticket.event, "guest_message_unprocessed", ticket=binding.ticket, severity="critical",
                    dedupe_key=f"inbox-dead:{row.id}:{binding.ticket_id}", detail={"inbox_id": row.id})
    log.error("inbox item %s is dead after %s attempts; %s ticket(s) alerted", row.id, row.attempts, len(bindings))


def handle_message(inb: Inbound) -> None:
    from messaging import router

    router.route(inb)


def _process(row: WebhookInbox, now) -> None:
    inb = inbound_from_row(row)
    try:
        with transaction.atomic():
            if inb.kind == "status":
                apply_status(inb.provider_message_id, inb.status, int(inb.timestamp.timestamp()), inb.errors)
            elif inb.kind == "echo":
                from ops.services.frontdesk import record_echo

                record_echo(inb.recipient_phone, inb.text or "", inb.provider_message_id)
            else:
                handle_message(inb)
            row.status = WebhookInbox.Status.PROCESSED
            row.processed_at = now
            row.attempts += 1
            row.save(update_fields=["status", "processed_at", "attempts"])
    except Exception as exc:  # noqa: BLE001 — any handler failure is retried, then dead-lettered
        log.exception("inbox item %s failed", row.id)
        row.attempts += 1
        row.last_error = type(exc).__name__[:200]
        if row.attempts >= MAX_ATTEMPTS:
            row.status = WebhookInbox.Status.DEAD
        else:
            row.next_attempt_at = now + backoff(row.attempts)
        row.save(update_fields=["attempts", "last_error", "status", "next_attempt_at"])
        if row.status == WebhookInbox.Status.DEAD:
            try:
                _alert_dead(row, inb)
            except Exception:  # noqa: BLE001 - the row is already DEAD and listed by inbox_dead; never lose that
                log.exception("inbox item %s: could not raise the dead-message alert", row.id)


def process_inbox(now=None, limit: int = 100) -> int:
    """Each message in its own transaction, under the inbox lock, oldest due first: messages are still handled one at
    a time and in id order across workers. A worker that finds the lock taken leaves the inbox to the holder."""
    now = now or timezone.now()
    done = 0
    while done < limit:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_try_advisory_xact_lock(%s, %s)", _INBOX_LOCK)
                if not cursor.fetchone()[0]:
                    return done
            row = (WebhookInbox.objects.filter(status=WebhookInbox.Status.RECEIVED)
                   .exclude(next_attempt_at__gt=now).order_by("id").first())
            if row is None:
                return done
            with correlated():
                _process(row, now)
        done += 1
    return done
