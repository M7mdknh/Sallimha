"""The audit table refuses TRUNCATE too (ADR-0003 #13; B03-01). Row triggers never fire on TRUNCATE, so `flush` or a
stray script could empty it. Only a connection that sets `sallimha.allow_truncate=on` may, and settings set that for
local/test connections only (test isolation and the demo reset); staging and production connections never do.

This guards against mistakes, not against the table's owner, who can drop the trigger: separate database roles
(ADR-0003, docs/PRODUCTION_SETUP.md) are the control for that."""

from django.db import migrations

FORWARD = """
CREATE OR REPLACE FUNCTION core_auditevent_no_truncate() RETURNS trigger AS $$
BEGIN
    IF current_setting('sallimha.allow_truncate', true) = 'on' THEN
        RETURN NULL;
    END IF;
    RAISE EXCEPTION 'core_auditevent is append-only (TRUNCATE blocked)'
        USING ERRCODE = 'P0001';
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER core_auditevent_no_truncate
    BEFORE TRUNCATE ON core_auditevent
    FOR EACH STATEMENT EXECUTE FUNCTION core_auditevent_no_truncate();
"""

REVERSE = """
DROP TRIGGER IF EXISTS core_auditevent_no_truncate ON core_auditevent;
DROP FUNCTION IF EXISTS core_auditevent_no_truncate();
"""


class Migration(migrations.Migration):
    dependencies = [("core", "0007_idempotency_fingerprint")]
    operations = [migrations.RunSQL(FORWARD, REVERSE)]
