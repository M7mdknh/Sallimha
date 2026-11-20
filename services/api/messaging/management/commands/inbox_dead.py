"""Customers' WhatsApp messages that could not be processed (B05-02; docs/runbooks/dead-letter-replay.md):

    manage.py inbox_dead                                      # list: id, kind, received, attempts, error
    manage.py inbox_dead --replay ID --operator "your name"   # process it again (audited)

Prints no phone number and no message text. Replay is safe: every failed attempt was rolled back, so a dead row
has never been applied."""

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone

from core.audit import audit
from messaging.models import WebhookInbox


class Command(BaseCommand):
    help = "List dead inbox rows, or replay one (audited). No personal data is printed."

    def add_arguments(self, parser):
        parser.add_argument("--replay", type=int, help="id of a DEAD inbox row to process again")
        parser.add_argument("--operator", help="your name (required with --replay)")

    def handle(self, *args, replay=None, operator=None, **options):
        if replay is None:
            rows = WebhookInbox.objects.filter(status=WebhookInbox.Status.DEAD).order_by("id")
            for row in rows:
                self.stdout.write(f"{row.id} {row.kind} received {row.received_at:%Y-%m-%d %H:%M} UTC, "
                                  f"{row.attempts} attempts, last error {row.last_error or '-'}")
            self.stdout.write(f"{rows.count()} dead inbox row(s)")
            return
        operator = (operator or "").strip()[:60]
        if not operator:
            raise CommandError("--operator is required with --replay")
        with transaction.atomic():
            row = WebhookInbox.objects.select_for_update().filter(pk=replay).first()
            if row is None or row.status != WebhookInbox.Status.DEAD:
                raise CommandError(f"inbox row {replay} is not a dead row")
            if row.payload.get("redacted"):
                raise CommandError(f"inbox row {replay} was redacted by data retention and cannot be replayed")
            row.status, row.attempts, row.next_attempt_at, row.last_error = (
                WebhookInbox.Status.RECEIVED, 0, timezone.now(), "")
            row.save(update_fields=["status", "attempts", "next_attempt_at", "last_error"])
            audit("inbox.replay", actor_id=None, actor_label=f"server-operator:{operator}", channel="system",
                  entity_type="inbox", entity_id=row.id, summary={"operator": operator, "kind": row.kind})
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_notify('sallimha_work', 'inbox')")
        self.stdout.write(f"inbox row {replay} queued again; the worker processes it on its next pass")
