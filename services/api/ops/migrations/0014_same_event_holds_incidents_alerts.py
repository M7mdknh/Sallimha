from django.db import migrations

# ADR-0003 #10 (B03-07): a hold, incident or alert that names a ticket must belong to the ticket's event, as tasks and
# requests already must (0002). The ticket is optional on these rows; MATCH SIMPLE skips the check when it is null.
FORWARD = """
ALTER TABLE ops_safetyhold
    ADD CONSTRAINT ops_safetyhold_same_event_ticket
    FOREIGN KEY (event_id, ticket_id) REFERENCES ops_ticket (event_id, id) DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE ops_incident
    ADD CONSTRAINT ops_incident_same_event_ticket
    FOREIGN KEY (event_id, ticket_id) REFERENCES ops_ticket (event_id, id) DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE ops_alert
    ADD CONSTRAINT ops_alert_same_event_ticket
    FOREIGN KEY (event_id, ticket_id) REFERENCES ops_ticket (event_id, id) DEFERRABLE INITIALLY IMMEDIATE;
"""

REVERSE = """
ALTER TABLE ops_safetyhold DROP CONSTRAINT IF EXISTS ops_safetyhold_same_event_ticket;
ALTER TABLE ops_incident DROP CONSTRAINT IF EXISTS ops_incident_same_event_ticket;
ALTER TABLE ops_alert DROP CONSTRAINT IF EXISTS ops_alert_same_event_ticket;
"""


class Migration(migrations.Migration):
    dependencies = [("ops", "0013_vehicle_catalogue")]
    operations = [migrations.RunSQL(FORWARD, REVERSE)]
