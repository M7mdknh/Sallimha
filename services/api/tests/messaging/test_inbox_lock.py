"""The inbox lock lives inside one transaction (ADR-0017). Through a transaction-mode pooler (Neon's pooled URL) a
session-level lock and its unlock can run on different server connections: the lock is then held forever and no
customer message is processed again, or two passes process the inbox at once."""

import re
from pathlib import Path

from django.db import connection
from django.utils import timezone

from messaging import inbound
from messaging.simulator import build_message_payload, post_inbound

API = Path(__file__).resolve().parents[2]
SESSION_LOCK = re.compile(r"pg_(try_)?advisory_lock(_shared)?\s*\(|pg_advisory_unlock")


def test_no_session_level_advisory_lock_in_the_app():
    offenders = [str(p.relative_to(API)) for p in API.rglob("*.py")
                 if "tests" not in p.parts and ".venv" not in p.parts and SESSION_LOCK.search(p.read_text())]
    assert offenders == []


def _inbox_lock_held() -> bool:
    with connection.cursor() as cursor:
        cursor.execute("SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' AND classid = %s AND objid = %s "
                       "AND pid = pg_backend_pid() AND granted", list(inbound._INBOX_LOCK))
        return cursor.fetchone()[0] > 0


def test_each_message_is_handled_under_the_lock_inside_its_transaction(db, monkeypatch):
    seen = []

    def handle(inb):
        seen.append(_inbox_lock_held())

    monkeypatch.setattr(inbound, "handle_message", handle)
    for text in ("one", "two"):
        post_inbound(build_message_payload(from_phone="+966501234567", text=text))
    assert inbound.process_inbox(timezone.now()) == 2
    assert seen == [True, True]
